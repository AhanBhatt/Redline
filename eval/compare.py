"""Matched cold CLI geometry trials. Never sends a STEP file to a remote service."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import sysconfig
import tempfile
from importlib import metadata
from pathlib import Path
from random import Random
from time import perf_counter

from api import geometry

from .run import fingerprint, millis, observation
from .score import timing
from .suites import SEED, standard, stress

PINS = {
    "cadelta": "05e3798ba6a1b5b0cd9e2b9e047d5dbb770444de",
    "caddiff": "6a04141f3d8e0b86227820f99cf0147e2cc1197b",
}


def command(tool):
    if tool == "redline":
        return [sys.executable, "-m", "eval.compare", "--pair"]
    # Match the executable to the exact VCS install, not another tool on PATH.
    try:
        source = metadata.distribution(tool).read_text("direct_url.json")
    except metadata.PackageNotFoundError as exc:
        raise ValueError("distribution not installed") from exc
    if not source or json.loads(source).get("vcs_info", {}).get("commit_id") != PINS[tool]:
        raise ValueError("distribution lacks pinned VCS provenance")
    exe = Path(sysconfig.get_path("scripts")) / (tool + (".exe" if os.name == "nt" else ""))
    if not exe.is_file():
        raise ValueError("missing CLI")
    return [str(exe), "diff"] if tool == "caddiff" else [str(exe)]


def changed(tool, report, code):
    if tool == "cadelta":
        counts = report["counts"]
        values = [counts[k] for k in ("added", "removed", "moved", "unchanged")]
        if any(type(n) is not int or n < 0 for n in values) or not sum(values):
            raise ValueError("Invalid or empty counts")
        result = bool(sum(values[:3]))
    elif tool == "caddiff":
        result = report["summary"]["has_differences"]
    else:
        result = report["changed"]
    expected = int(result) if tool == "caddiff" else 0
    if type(result) is not bool or code != expected:
        raise ValueError("Manifest/exit mismatch")
    return result


def trial(tool, cli, folder):
    output = folder / "report.json"
    cmd = [*cli, str(folder / "a.step"), str(folder / "b.step")]
    if tool == "cadelta":
        cmd.extend(["-o", str(folder / "diff.step"), "--report", str(output)])
    elif tool == "caddiff":
        cmd.extend(["-o", str(folder / "report")])
        output = folder / "report" / "diff_manifest.json"
    else:
        cmd.append(str(output))
    start = perf_counter()
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=120, check=False)
        report = json.loads(output.read_text(encoding="utf-8"))
        answer = changed(tool, report, proc.returncode)
        result = {"changed": answer}
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired) as exc:
        result = {"error": type(exc).__name__}
    return {**result, "ms": millis(start)}


def workload():
    # Fix a small common subset before reading results. Four changed, four unchanged.
    dev, labels = standard("dev")
    additional, stress_labels = stress()
    for pattern in ("match", "extra", "missing", "unchanged"):
        sample = next(s for s in dev if labels[s.uid].pattern == pattern)
        yield sample, bool(labels[sample.uid].observed)
    for pattern in ("exchange", "small", "reexport", "renumber"):
        sample = next(
            s
            for s in additional
            if s.design == "plate-0" and stress_labels[s.uid].pattern == pattern
        )
        yield sample, bool(stress_labels[sample.uid].observed)


def compare(repeats):
    tools = {}
    commands = {}
    for tool in ("redline", *PINS):
        try:
            commands[tool] = command(tool)
            tools[tool] = {"trials": []}
        except ValueError as exc:
            tools[tool] = {"untested": str(exc)}
    rng = Random(SEED)
    inputs = []
    for sample, expected in workload():
        a, b = sample.export(geometry.make_step)
        inputs.append(
            {
                "id": sample.uid,
                "changed": expected,
                "sha256": [hashlib.sha256(data).hexdigest() for data in (a, b)],
            }
        )
        for index in range(repeats):
            order = list(commands)
            rng.shuffle(order)
            for tool in order:
                with tempfile.TemporaryDirectory() as directory:
                    folder = Path(directory)
                    (folder / "a.step").write_bytes(a)
                    (folder / "b.step").write_bytes(b)
                    record = trial(tool, commands[tool], folder)
                tools[tool]["trials"].append(
                    {
                        "id": sample.uid,
                        "repeat": index,
                        "correct": record.get("changed") == expected,
                        **record,
                    }
                )
    for tool in commands:
        trials = tools[tool]["trials"]
        completed = [row for row in trials if "error" not in row]
        tools[tool].update(
            n=len(trials),
            failed=len(trials) - len(completed),
            coverage=len(completed) / len(trials),
            correct=sum(row["correct"] for row in trials),
            cold_cli=timing([row["ms"] for row in completed]),
        )
    return {
        "pins": PINS,
        "source_sha256": fingerprint(),
        "seed": SEED,
        "inputs": inputs,
        "kernel": os.getenv("REDLINE_KERNEL", "analytic"),
        "tools": tools,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pair", nargs=3, type=Path, metavar=("A", "B", "REPORT"))
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.pair:
        a, b, output = args.pair
        matches = geometry.correspond(
            geometry.extract(a.read_bytes()), geometry.extract(b.read_bytes())
        )
        with output.open("x", encoding="utf-8") as report:
            json.dump({"changed": bool(observation(matches))}, report)
        return
    if args.repeats < 1 or (args.out and args.out.exists()):
        parser.error("Choose positive repeats and a fresh output path")
    result = compare(args.repeats)
    print(
        json.dumps(
            {
                tool: {k: v for k, v in values.items() if k != "trials"}
                for tool, values in result["tools"].items()
            },
            indent=2,
        )
    )
    if args.out:
        args.out.parent.mkdir(exist_ok=True, parents=True)
        with args.out.open("x", encoding="utf-8", newline="\n") as report:
            json.dump(result, report, indent=2)
            report.write("\n")


if __name__ == "__main__":
    main()
