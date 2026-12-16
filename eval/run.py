"""Run a local matched review experiment against STEP bytes with independent scoring."""

import argparse
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from time import perf_counter

from api import geometry

from .score import peak_mib, score
from .suites import SEED, held_out, standard, stress


def fingerprint():
    digest = hashlib.sha256()
    for directory in ("api", "eval"):
        for path in sorted(Path(directory).glob("*.py")):
            digest.update(path.as_posix().encode())
            digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def position(hole):
    return round(hole["x_mm"], 6), round(hole["y_mm"], 6)


def addition_key(hole):
    x, y = position(hole)
    return f"@{x:g},{y:g}"


def observation(matches):
    """Canonicalize measurements after thresholding. Keep small stress edits visible."""
    edits = {}
    for match in matches:
        old, new, key = match["before"], match["after"], match["id"]
        if old is None:
            edits[addition_key(new)] = round(new["diameter_mm"], 6)
        elif new is None:
            edits[key] = "remove"
        else:
            x, y = position(old)
            u, v = position(new)
            if (x - u) ** 2 + (y - v) ** 2 > geometry.EPS_MM**2:
                edits[key] = ["move", u, v]
            if abs(old["diameter_mm"] - new["diameter_mm"]) > geometry.EPS_MM:
                diameter = round(new["diameter_mm"], 6)
                edits[key] = [*edits[key], diameter] if key in edits else diameter
    return edits


def request(intent):
    if intent["status"] == "ambiguous":
        return None
    result = {}
    for edit in intent["edits"]:
        op = edit.get("op", "diameter")
        if op == "add":
            result[addition_key(edit)] = edit["target_mm"]
        elif op == "remove":
            result[edit["id"]] = "remove"
        elif op == "move":
            result[edit["id"]] = ["move", *position(edit)]
        else:
            target, tol = edit["target_mm"], edit.get("tolerance_mm")
            result[edit["id"]] = [target, tol] if tol else target
    return result


def millis(since):
    return round((perf_counter() - since) * 1000, 3)


def predict_pair(a_bytes, b_bytes, note, mode, original_reader, revised_reader):
    from api import predict

    if mode != "direct":
        from api import decide

    start = perf_counter()
    result = {"decision": "ERROR"}
    try:
        a = original_reader(a_bytes)
        b = revised_reader(b_bytes)
        matches = geometry.correspond(a, b)
        result["observed"] = observation(matches)
    except ValueError:
        result["decision"] = "REVIEW"
    except (OSError, TypeError, RuntimeError, KeyError, ImportError) as e:
        result["error"] = "geometry." + type(e).__name__
    result["geometry_ms"] = millis(start)
    if "observed" in result:
        try:
            if mode == "direct":
                revised = [m["after"] for m in matches if m["after"]]
                result["decision"] = predict.direct(note, a["holes"], revised)
            else:
                intent = predict.parse(note, a["holes"], mode)
                result["requested"] = request(intent)
                result["provider"] = intent["provider"]
                result["decision"] = decide.reconcile(intent, matches)["decision"]
        except (ValueError, OSError, TypeError, RuntimeError, KeyError) as e:
            result["error"] = "interpretation." + type(e).__name__
    result["pipeline_ms"] = millis(start)
    return result


def benchmark(samples, mode, cache):
    # Keys are the complete input bytes, so renumbered entities miss. No prediction reuse.
    reader = lru_cache(64)(geometry.extract)
    original = geometry.extract if cache == "off" else reader
    revised = reader if cache == "both" else geometry.extract
    rows = []
    for sample in samples:
        a, b = sample.export(geometry.make_step)
        digest = hashlib.sha256()
        for data in (a, b, sample.note.encode("utf-8")):
            digest.update(len(data).to_bytes(8))
            digest.update(data)
        result = predict_pair(a, b, sample.note, mode, original, revised)
        rows.append({"id": sample.uid, "input_sha256": digest.hexdigest(), **result})
    return rows, reader.cache_info().hits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("dev", "validation", "stress", "test"), default="dev")
    parser.add_argument(
        "--mode", choices=("regex", "rules", "ollama", "hybrid", "direct"), default="rules"
    )
    parser.add_argument("--cache", choices=("off", "original", "both"), default="off")
    parser.add_argument(
        "--out", type=Path, help="Write a new JSON report including per-pair results"
    )
    parser.add_argument("--limit", type=int, help="Smoke-test the first N deterministic pairs only")
    parser.add_argument(
        "--freeze", type=Path, help="Predeclared settings JSON for the held-out run"
    )
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--answers", type=Path)
    args = parser.parse_args()
    if args.out and args.out.exists():
        parser.error("Choose a fresh --out file")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    metadata = {
        "source_sha256": fingerprint(),
        "seed": SEED,
        "mode": args.mode,
        "cache": args.cache,
        "kernel": os.getenv("REDLINE_KERNEL", "analytic"),
        "suite": args.suite,
    }
    if args.mode in {"ollama", "hybrid", "direct"}:
        metadata["model"] = os.environ.get("REDLINE_MODEL")
        if not metadata["model"]:
            parser.error("Set REDLINE_MODEL explicitly to record a reproducible live run")
        from api.predict import metadata as model_metadata

        metadata.update(model_metadata())
    if args.suite == "test":
        if not all((args.freeze, args.inputs, args.answers, args.out)) or args.limit:
            parser.error("Require --freeze, --inputs, --answers and --out with no --limit")
        if metadata not in json.loads(args.freeze.read_text(encoding="utf-8")):
            parser.error("Run differs from the predeclared study")
        samples, gold = held_out(args.inputs, args.answers)
    elif args.suite == "stress":
        samples, gold = stress()
    else:
        samples, gold = standard(args.suite)
    samples = samples[: args.limit]
    gold = {s.uid: gold[s.uid] for s in samples}
    rows, hits = benchmark(samples, args.mode, args.cache)
    if metadata["source_sha256"] != fingerprint():
        parser.error("Source changed during this experiment. Run again on a fixed checkout.")
    results = score(gold, rows)
    results["inputs_sha256"] = hashlib.sha256(
        b"".join(bytes.fromhex(r["input_sha256"]) for r in rows)
    ).hexdigest()
    results.update(cache_hits=hits, peak_process_mib=peak_mib())
    report = {"settings": metadata, "summary": results, "predictions": rows}
    print(json.dumps(report["summary"], indent=2))
    if args.out:
        args.out.parent.mkdir(exist_ok=True, parents=True)
        with args.out.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(report, out, allow_nan=False, separators=(",", ":"))
            out.write("\n")


if __name__ == "__main__":
    main()
