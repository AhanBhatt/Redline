"""Public geometry boundary. Only measured features leave the CAD worker."""

import math
import os

from .step_writer import make_step as make_step

EPS_MM = 0.001


def extract(data: bytes) -> dict:
    """Decode a millimetre STEP solid and optionally require independent OCCT validation."""
    from .step_reader import measure

    try:
        result = measure(data)
    except (KeyError, IndexError, TypeError, UnicodeError, ArithmeticError) as exc:
        raise ValueError("Malformed STEP data or missing entity") from exc
    kernel = os.getenv("REDLINE_KERNEL", "analytic")
    if kernel == "occt":
        from .step_occt import verify

        result["residual_mm3"] = verify(data, result)
    elif kernel != "analytic":
        raise ValueError("Unknown geometry kernel")
    return dict(result, validation=kernel)


def _dist(a, b):
    return math.hypot(a["x_mm"] - b["x_mm"], a["y_mm"] - b["y_mm"])


def _rotated(old, new, matches):
    """A common rotation around the part origin is unsafe to report as edits."""
    pairs = [
        (complex(old[i]["x_mm"], old[i]["y_mm"]), complex(new[j]["x_mm"], new[j]["y_mm"]))
        for i, j in matches.items()
    ]
    if len(pairs) < 2 or any(abs(abs(x) - abs(y)) > EPS_MM for x, y in pairs):
        return False
    x, y = max(pairs, key=lambda pair: abs(pair[0]))
    if abs(x - y) <= EPS_MM or abs(y) <= EPS_MM or abs(x) <= EPS_MM:
        return False
    turn = (y / x) / abs(y / x)
    return all(abs(a * turn - b) <= EPS_MM for a, b in pairs)


def correspond(a: dict, b: dict) -> list[dict]:
    """Pair fixed centers first. Accept shifts only on isolated candidate edges.

    Neither labels nor diameters in the revision influence assignment. A nearby
    competing candidate must be reviewed even if one assignment is cheaper.
    """
    fields = ("width_mm", "length_mm", "thickness_mm", "corner_radius_mm")
    if a["family"] != b["family"] or any(abs(a[k] - b[k]) > EPS_MM for k in fields):
        raise ValueError("Changed envelope or family. Verify the original and revised parts.")
    old, new = a["holes"], b["holes"]
    for items in (old, new):
        if any(_dist(h, g) <= EPS_MM for i, h in enumerate(items) for g in items[:i]):
            raise ValueError("Ambiguous or duplicate hole centers")
    if len({h["id"] for h in old}) != len(old):
        raise ValueError("Duplicate original feature IDs")
    original, revised = set(range(len(old))), set(range(len(new)))
    matches = {}
    limit = min(10.0, 0.1 * min(a["width_mm"], a["length_mm"]))
    for radius in (EPS_MM, limit):
        candidates = [(i, j) for i in original for j in revised if _dist(old[i], new[j]) <= radius]
        for i, j in candidates:
            if i not in original or j not in revised:
                raise ValueError("Ambiguous hole correspondence. Check positions manually.")
            matches[i] = j
            original.remove(i)
            revised.remove(j)
    if original and revised:
        raise ValueError("Cannot distinguish moved holes from replacements or rotation")
    if not original and not revised and _rotated(old, new, matches):
        raise ValueError("Possible pattern rotation. Check the reference frame.")
    rows = []
    for i, before in enumerate(old):
        key = before["id"]
        after = dict(new[matches[i]], id=key) if i in matches else None
        rows.append(dict(id=key, before=before, after=after))
    for j in sorted(revised, key=lambda j: (-new[j]["y_mm"], new[j]["x_mm"])):
        key = f"H{len(rows) + 1}"
        rows.append(dict(id=key, before=None, after=dict(new[j], id=key)))
    return rows
