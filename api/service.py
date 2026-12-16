import json
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import mock
from .importers import read_bundle
from .store import Conflict, Store, sha

LOG = logging.getLogger("redline")
BUILD = sha(b"".join(f.read_bytes() for f in sorted(Path(__file__).parent.glob("*.py"))))


def config(mode, manual="", evidence=""):
    live = mode in ("hybrid", "ollama") and not manual
    return {
        "mode": mode,
        "manual": manual,
        "evidence": evidence,
        "build": BUILD,
        "kernel": os.getenv("REDLINE_KERNEL", "analytic"),
        "model": os.getenv("REDLINE_MODEL", "") if live else None,
        "server_hash": sha(os.getenv("REDLINE_OLLAMA", "http://127.0.0.1:11434").encode())
        if live
        else None,
        "cpu": os.getenv("REDLINE_CPU", "0") if live else None,
        "timeout": os.getenv("REDLINE_TIMEOUT", "120") if live else None,
    }


def analyze(store, run, stop=lambda: False):
    case = run["case"]
    settings = run["config"]
    args = [sys.executable, "-m", "api.worker", str(store.blobs), case["original"], case["revised"]]
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        expiry = time.monotonic() + float(os.getenv("REDLINE_CAD_TIMEOUT", "30"))
        while True:
            if stop() or time.monotonic() > expiry:
                process.kill()
                raise ValueError(
                    "CAD worker timed out or was cancelled. Check the files and retry."
                )
            try:
                out = process.communicate(timeout=0.2)[0]
                break
            except subprocess.TimeoutExpired:
                continue
    if process.returncode or not out.strip():
        raise ValueError("The CAD worker failed. Verify the solid and retry.")
    measurements = json.loads(out.strip().splitlines()[-1])
    if "error" in measurements:
        raise ValueError(measurements["error"])
    if "solid_difference" in measurements:
        reason = measurements["review_reason"]
        return {
            "decision": "REVIEW",
            "reason": reason,
            "findings": [],
            "solid_difference": measurements["solid_difference"],
            "draft": "Check the full solid comparison against the request. " + reason,
            "interpret_ms": 0,
        }
    from .decide import reconcile
    from .predict import parse

    manual = settings["manual"]
    start = time.monotonic()
    try:
        intent = parse(
            manual or case["note"],
            measurements["original"]["holes"],
            "rules" if manual else settings["mode"],
        )
        measurements["intent"] = intent
        result = reconcile(intent, measurements["matches"])
    except ValueError as exc:
        return {
            **measurements,
            "decision": "REVIEW",
            "reason": str(exc),
            "findings": [],
            "draft": "",
        }
    # A paraphrase cannot independently establish clearance.
    if manual and result["decision"] == "PASS":
        result.update(
            decision="REVIEW",
            reason="Manual interpretation matches. Obtain a revised written request before approval.",
            draft="Please confirm this interpretation in a revised written request.\n\n" + manual,
        )
    return {**measurements, **result, "interpret_ms": round((time.monotonic() - start) * 1000)}


class Service:
    def __init__(self, root):
        self.store = Store(root)
        self.stop = threading.Event()
        self.watch = self.store.root / "watch"
        self.watch.mkdir(exist_ok=True)
        self.errors = {}
        self.threads = []

    def start(self):
        self.store.recover()
        for task in (self.next_job, self.housekeeping):
            thread = threading.Thread(target=self.loop, args=(task,), daemon=True)
            thread.start()
            self.threads.append(thread)

    def loop(self, task):
        while not self.stop.is_set():
            try:
                task()
            except Exception:
                LOG.exception("Background job failed")
            self.stop.wait(0.15 if task == self.next_job else 1)

    def close(self):
        self.stop.set()
        for thread in self.threads:
            thread.join(timeout=1)

    def next_job(self):
        with self.store.db() as db:
            row = db.execute(
                "SELECT id FROM runs WHERE state='queued' ORDER BY rowid LIMIT 1"
            ).fetchone()
        if row:
            self.execute(row["id"])

    def execute(self, rid):
        store = self.store
        if not store.transition(rid, "queued", "running"):
            return
        start = time.monotonic()
        try:
            result = analyze(
                store,
                store.run(rid),
                lambda: self.stop.is_set() or store.run(rid)["state"] != "running",
            )
            state = "done" if "interpret_ms" in result else "failed"
        except Exception as exc:
            reason = (
                str(exc)
                if isinstance(exc, ValueError)
                else "Analysis failed. Verify dependencies and input files."
            )
            LOG.warning("Run %s ended with %s", rid, type(exc).__name__)
            result = {"decision": "REVIEW", "reason": reason, "findings": [], "draft": ""}
            state = "failed"
        if not self.stop.is_set():
            store.transition(
                rid, "running", state, result, round((time.monotonic() - start) * 1000)
            )

    def housekeeping(self):
        with self.store.db() as db:
            due = db.execute(
                "SELECT idempotency_key FROM outbox WHERE status='pending' AND due<=?",
                (time.time(),),
            ).fetchall()
        for row in due:
            mock.deliver(self.store, row[0], failures=int(os.getenv("REDLINE_MOCK_FAILURES", "0")))
        errors = {}
        for folder in sorted(self.watch.iterdir()):
            if folder.is_symlink() or folder.resolve().parent != self.watch.resolve():
                continue
            marker = folder / "ready.json"
            if not marker.is_file():
                continue
            try:
                case = read_bundle(self.store, folder)
                self.store.schedule(case["id"], config(os.getenv("REDLINE_MODE", "rules")))
                marker.replace(folder / "imported.json")
            except (OSError, ValueError, OverflowError, Conflict) as e:
                errors[folder.name] = str(e)[:500]
        self.errors = errors
