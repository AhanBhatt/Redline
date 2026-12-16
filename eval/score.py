"""No model calls here. Join predictions to scoring keys by ID, retaining failures."""

import math
import sys
from collections import Counter


def peak_mib():
    if sys.platform == "win32":
        import psutil

        return round(psutil.Process().memory_info().peak_wset / 2**20, 2)
    import resource

    units = 2**20 if sys.platform == "darwin" else 1024
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / units, 2)


def timing(durations):
    ordered = sorted(durations)
    if not ordered:
        return {"n": 0}
    return {
        "n": len(ordered),
        "p50_ms": ordered[math.ceil(0.50 * len(ordered)) - 1],
        "p95_ms": ordered[math.ceil(0.95 * len(ordered)) - 1],
    }


def score(gold, predictions):
    rows = {row["id"]: row for row in predictions}
    if not rows or rows.keys() != gold.keys() or len(rows) != len(predictions):
        raise ValueError("Require exactly one prediction per scoring key")
    matrix = {label: Counter() for label in sorted({v.decision for v in gold.values()})}
    correct = observed = requested = complete = 0
    decisions = {"PASS", "HOLD", "CLARIFY"}
    for key, row in rows.items():
        truth = gold[key]
        label = row["decision"]
        if label not in decisions | {"ERROR", "REVIEW"}:
            raise ValueError("Unrecognized recommendation")
        matrix[truth.decision][label] += 1
        correct += label == truth.decision
        if truth.decision != "REVIEW":
            got = row.get("observed") == truth.observed
            want = "requested" in row and row["requested"] == truth.requested
            observed += got
            requested += want
            complete += got and want and label == truth.decision
    f1 = {}
    for label, counts in matrix.items():
        total = counts.total() + sum(v[label] for v in matrix.values())
        f1[label] = 2 * counts[label] / total
    n = len(rows)
    unsupported = matrix.get("REVIEW", Counter())
    supported = n - unsupported.total()
    nonpasses = n - matrix.get("PASS", Counter()).total()
    false_passes = sum(v["PASS"] for k, v in matrix.items() if k != "PASS")
    failures = Counter(r["error"] for r in rows.values() if "error" in r)
    covered = sum(r["decision"] in decisions for r in rows.values())
    extra = Counter(
        rows[key]["decision"] for key, value in gold.items() if value.pattern in {"extra", "third"}
    )
    return {
        "n": n,
        "correct": correct,
        "accuracy": round(correct / n, 6),
        "macro_f1": round(sum(f1.values()) / len(f1), 6),
        "f1": {k: round(v, 6) for k, v in f1.items()},
        "actual_by_predicted": matrix,
        "true_passes": matrix.get("PASS", Counter())["PASS"],
        "pass_cases": n - nonpasses,
        "false_passes": false_passes,
        "nonpass_cases": nonpasses,
        "extra_change_decisions": extra,
        "unsupported": unsupported.total(),
        "unsupported_caught": unsupported["REVIEW"],
        "recommendations": covered,
        "coverage": round(covered / n, 6),
        "errors": failures,
        "error_rate": round(failures.total() / n, 6),
        "observed_exact": observed,
        "edit_cases": supported,
        "requested_exact": requested if any("requested" in r for r in rows.values()) else None,
        "joint_exact": complete if any("requested" in r for r in rows.values()) else None,
        "timing": {
            field: {
                "first_ms": predictions[0][field],
                "warm": timing([r[field] for r in predictions[1:]]),
            }
            for field in ("geometry_ms", "pipeline_ms")
            if field in predictions[0]
        },
    }
