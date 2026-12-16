"""Reconcile requested edits against a complete one-to-one correspondence."""

from math import hypot
from typing import Literal

from .predict import EPS, Edit, Hole, Intent, Record


class Match(Record):
    id: str
    before: Hole | None
    after: Hole | None


class Finding(Match):
    kind: Literal["matched", "extra", "wrong", "missing", "unclear"]
    expected: Hole | None
    quote: str
    explanation: str


class Recommendation(Record):
    decision: Literal["PASS", "HOLD", "CLARIFY"]
    reason: str
    findings: list[Finding]
    draft: str


def _same(a, b, tolerance=0):
    if a is None or b is None:
        return a is b
    # One numerical gate for identity. Never use a drawing tolerance on a
    # feature or dimension that the buyer did not explicitly authorize.
    return (
        abs(a.diameter_mm - b.diameter_mm) <= (tolerance or EPS) + 1e-12
        and hypot(a.x_mm - b.x_mm, a.y_mm - b.y_mm) <= EPS
    )


def _describe(h):
    return (
        "no hole"
        if h is None
        else f"Ø{h.diameter_mm:.6f}".rstrip("0").rstrip(".") + f" mm at ({h.x_mm:g}, {h.y_mm:g})"
    )


def _expected(match: Match, edits: list[Edit]):
    expected = match.before
    tolerance = 0
    for e in edits:
        if e.op == "remove":
            expected = None
        elif e.op == "add":
            expected = Hole(id=match.id, x_mm=e.x_mm, y_mm=e.y_mm, diameter_mm=e.target_mm)
            tolerance = e.tolerance_mm
        elif e.op == "diameter":
            expected = Hole(
                id=match.id, x_mm=expected.x_mm, y_mm=expected.y_mm, diameter_mm=e.target_mm
            )
            tolerance = e.tolerance_mm
        elif e.op == "move":
            expected = Hole(id=match.id, x_mm=e.x_mm, y_mm=e.y_mm, diameter_mm=expected.diameter_mm)
    return expected, tolerance


def _finding(match: Match, edits: list[Edit], intent: Intent):
    original, actual = match.before, match.after
    if not edits and _same(original, actual):
        return None
    quote = (
        edits[0].quote
        if len(edits) == 1
        else intent.constraint
        if not edits and intent.constraint
        else intent.note
    )
    expected, tol = _expected(match, edits)
    if intent.status == "ambiguous":
        kind = "unclear"
        reason = "Measured change. The request does not establish the intended result."
        expected = None
    elif not edits:
        kind = "extra"
        reason = (
            f"No change authorized. Expected {_describe(expected)}, measured {_describe(actual)}."
        )
    elif _same(expected, actual, tol):
        kind = "matched"
        reason = f"The measured result matches the request for {_describe(expected)}."
    elif _same(original, actual):
        kind = "missing"
        reason = f"Expected {_describe(expected)}. The revision is unchanged here."
    else:
        kind = "wrong"
        reason = f"Expected {_describe(expected)}, measured {_describe(actual)}."
    if tol:
        reason += f" Specified diameter tolerance ±{tol:g} mm."
    return Finding(
        id=match.id,
        before=original,
        after=actual,
        expected=expected,
        quote=quote,
        kind=kind,
        explanation=reason,
    )


def _changes(intent, rows):
    """A new hole has no original ID. Bind it by the specified position."""
    by_id = {r.id: [] for r in rows}
    if len(by_id) != len(rows):
        raise ValueError("Repeated match identifier.")
    original = {r.id for r in rows if r.before}
    for edit in intent.edits:
        if edit.op != "add":
            if edit.id not in original:
                raise ValueError("The requested feature has no original measurement.")
            by_id[edit.id].append(edit)
            continue
        candidates = [
            r.id
            for r in rows
            if not r.before
            and r.after
            and hypot(edit.x_mm - r.after.x_mm, edit.y_mm - r.after.y_mm) <= EPS
        ]
        if len(candidates) > 1 or candidates and by_id[candidates[0]]:
            raise ValueError("Ambiguous added hole. Check centers.")
        if not candidates:
            # Keep a missing requested feature visible, even without a real rim.
            uid = f"H{len(rows) + 1}"
            if uid in by_id:
                raise ValueError("Cannot assign the requested feature.")
            rows.append(Match(id=uid, before=None, after=None))
            by_id[uid] = [edit]
        else:
            by_id[candidates[0]] = [edit]
    return by_id


def reconcile(intent: dict, matches: list[dict]) -> dict:
    request = Intent.model_validate(intent)
    if (request.status == "edit") != bool(request.edits):
        raise ValueError("Inconsistent edit list.")
    rows = [Match.model_validate(row) for row in matches]
    edits = _changes(request, rows)
    findings = [f for row in rows if (f := _finding(row, edits[row.id], request))]
    findings.sort(key=lambda f: f.kind == "matched")
    issues = [f for f in findings if f.kind != "matched"]
    if request.status == "ambiguous":
        decision = "CLARIFY"
        reason = request.reason
        draft = f"Please clarify the change request.\n\n{reason}\n\nInclude feature IDs, final dimensions and units."
    elif issues:
        decision = "HOLD"
        reason = (
            f"{len(issues)} discrepancy requires correction."
            if len(issues) == 1
            else f"{len(issues)} discrepancies require correction."
        )
        lines = ["Please return a corrected revision for review.", ""]
        for f in findings:
            if f.kind == "matched":
                action = "Keep"
            elif f.expected is None:
                lines.append(f"Remove {f.id} at ({f.after.x_mm:g}, {f.after.y_mm:g}) mm.")
                continue
            elif f.kind == "extra":
                action = "Restore"
            elif f.before is None:
                action = "Add"
            else:
                action = "Set"
            lines.append(f"{action} {f.id} — {_describe(f.expected)}.")
        draft = "\n".join(lines)
    else:
        decision = "PASS"
        reason = (
            "All requested changes match. No other edits found."
            if findings
            else "No changes requested or measured."
        )
        draft = reason + "\n\n" + "\n".join(f"{f.id} — {_describe(f.after)}." for f in findings)
        draft = draft.rstrip() + "\n\nPending human review."
    return Recommendation(
        decision=decision, reason=reason, findings=findings, draft=draft
    ).model_dump()
