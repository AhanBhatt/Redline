"""Build inputs and scoring keys separately. Only STEP bytes cross into measurement."""

import copy
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from random import Random

SEED = 173


@dataclass(frozen=True)
class Sample:
    uid: str
    design: str
    note: str
    a: dict
    b: dict
    transform: str = ""

    def export(self, writer):
        original = writer(self.a)
        revised = writer(self.b)
        if self.transform == "renumber":

            def renumber(match):
                return b"#%d" % (int(match[1]) + 12000)

            revised = re.sub(rb"#(\d+)", renumber, revised)
        if self.transform == "units":
            revised = revised.replace(b".MILLI.", b".CENTI.")
        return original, revised


@dataclass(frozen=True)
class Gold:
    pattern: str
    decision: str
    requested: dict | None
    observed: dict | None


def blank(w, h, t, x, y, mount, bore, family="plate"):
    holes = [
        {"id": f"H{i}", "x_mm": u, "y_mm": v, "diameter_mm": mount if i < 5 else bore}
        for i, (u, v) in enumerate([(-x, y), (x, y), (-x, -y), (x, -y), (0, 0)], 1)
    ]
    return {
        "family": family,
        "width_mm": w,
        "length_mm": h,
        "thickness_mm": t,
        "corner_radius_mm": 8 if family == "plate" else 0,
        "holes": holes,
    }


def revised(a, changes):
    b = copy.deepcopy(a)
    for hole in b["holes"]:
        if hole["id"] in changes:
            hole["diameter_mm"] = changes[hole["id"]]
    return b


def wording(validation, pattern, index, old, target, style):
    # Preserve the public development and validation distributions of the synthetic suite.
    name = (
        "back left mounting hole",
        "back right mounting hole",
        "front left mounting hole",
        "front right mounting hole",
        "center bore",
    )[index]
    variant = int(validation) * 2 + style
    if pattern == "unchanged":
        return (
            "Do not change any holes.",
            "Retain every original diameter.",
            "All five diameters stay as supplied.",
            "Carry over the original bores.",
        )[variant]
    if pattern == "ambiguous":
        return (
            "Enlarge one mounting hole.",
            "Make the center bore a bit wider.",
            "Open up a front mounting hole.",
            "Increase the middle diameter. Size pending.",
        )[variant]
    return (
        f"Change H{index + 1} from {old} to {target} mm. Leave all other holes unchanged.",
        f"Set the {name} diameter to {target} mm only.",
        f"Revise only H{index + 1} to Ø{target} mm, previously Ø{old} mm.",
        f"Only the {name} gets a new diameter of {target} mm.",
    )[variant]


def standard(split):
    """Seeded design groups with six counterfactuals per group. No held-out templates."""
    if split not in ("dev", "validation"):
        raise ValueError("Expected dev or validation")
    rng = Random(SEED)
    dimensions = rng.sample(
        [(w, h) for w in range(132, 177, 4) for h in range(86, 117, 4) if (w, h) != (140, 90)], 40
    )
    rows, labels = [], {}
    patterns = ["match", "extra", "missing", "wrong_value", "ambiguous", "unchanged"]
    for n, (w, h) in enumerate(dimensions[: 24 if split == "dev" else 32]):
        design = f"P{n + 1:02}"
        a = blank(
            w,
            h,
            rng.choice([8, 10, 12, 14]),
            w // 2 - rng.randint(16, 21),
            h // 2 - rng.randint(15, 19),
            rng.choice([8, 10, 12]),
            rng.choice([26, 28, 30, 32]),
        )
        for j, pattern in enumerate(patterns):
            i, style = (n + j) % 5, (n + j) % 2
            if pattern == "ambiguous":
                i = 4 if style else n // 2 % 2 + (2 if n >= 24 else 0)
            old = a["holes"][i]["diameter_mm"]
            target = old + rng.choice([2, 4, 6])
            key = f"H{i + 1}"
            requested = {key: target}
            observed = requested.copy()
            if pattern == "extra":
                other = a["holes"][(i + rng.randint(1, 4)) % 5]
                observed[other["id"]] = other["diameter_mm"] + 2
            elif pattern == "missing":
                observed = {}
            elif pattern == "wrong_value":
                observed[key] = old + (4 if target == old + 2 else 2)
            elif pattern == "ambiguous":
                requested = None
            elif pattern == "unchanged":
                requested = observed = {}
            if (n >= 24) != (split == "validation"):
                continue
            note = wording(n >= 24, pattern, i, old, target, style)
            uid = hashlib.sha256(f"redline-v1|{design}|{j}".encode()).hexdigest()[:12]
            rows.append(Sample(uid, design, note, a, revised(a, observed)))
            action = "CLARIFY" if requested is None else "PASS" if requested == observed else "HOLD"
            labels[uid] = Gold(pattern, action, requested, observed)
    Random(SEED).shuffle(rows)
    return rows, labels


def stress():
    """Fixed challenge set. Each pattern runs on two plate and two flange designs."""
    rows, labels = [], {}
    for family in ("plate", "flange"):
        for size in (0, 1):
            design = f"{family}-{size}"
            w = 150 + 12 * size
            a = blank(w, w if family == "flange" else 100, 8 + 2 * size, 36, 25, 8, 24, family)
            a["holes"][1]["diameter_mm"] = 10

            def add(
                tag, note, action, want, got, *, original=a, other=None, transform="", design=design
            ):
                uid = f"{design}-{tag}"
                b = revised(original, got) if other is None else other
                rows.append(Sample(uid, design, note, original, b, transform))
                labels[uid] = Gold(tag, action, want, got)

            keep = "Do not change any holes."
            b = copy.deepcopy(a)
            b["holes"].reverse()
            add("reexport", keep, "PASS", {}, {}, other=b)
            add("renumber", keep, "PASS", {}, {}, transform="renumber")
            add("exchange", keep, "HOLD", {}, {"H1": 10, "H2": 8})
            add("small", keep, "HOLD", {}, {"H1": 8.002})
            add("contradiction", "Set H1 to 12 mm. Set H1 to 14 mm.", "CLARIFY", None, {"H1": 12})
            add(
                "negation",
                "Do not change H1 to 12 mm. Retain every original diameter.",
                "HOLD",
                {},
                {"H1": 12},
            )
            add("blank", "", "CLARIFY", None, {})
            add(
                "two",
                "Set H2 to 12 mm. Set H1 to 9 mm.",
                "PASS",
                {"H1": 9, "H2": 12},
                {"H1": 9, "H2": 12},
            )
            add(
                "third",
                "Set H2 to 12 mm. Set H1 to 9 mm.",
                "HOLD",
                {"H1": 9, "H2": 12},
                {"H1": 9, "H2": 12, "H4": 11},
            )
            tol = "Set H1 to 10 mm ±0.1 mm."
            add("within", tol, "PASS", {"H1": [10, 0.1]}, {"H1": 10.05})
            add("outside", tol, "HOLD", {"H1": [10, 0.1]}, {"H1": 10.2})
            add("wrong-origin", "Change H2 from 9 to 12 mm.", "CLARIFY", None, {"H2": 12})
            b = copy.deepcopy(a)
            b["holes"][0]["x_mm"] = -35
            add("shift", keep, "HOLD", {}, {"H1": ["move", -35, 25]}, other=b)
            b = copy.deepcopy(a)
            b["holes"].pop(2)
            add("removed", keep, "HOLD", {}, {"H3": "remove"}, other=b)
            b = copy.deepcopy(a)
            b["holes"].append({"id": "H6", "x_mm": 0, "y_mm": 32, "diameter_mm": 6})
            add("added", keep, "HOLD", {}, {"@0,32": 6}, other=b)
            b = copy.deepcopy(a)
            b["holes"][0]["depth_mm"] = 4
            add("blind", keep, "REVIEW", None, None, other=b)
            add("unit", keep, "REVIEW", None, None, other=a, transform="units")
            symmetric = copy.deepcopy(a)
            for i, x in enumerate((-5, 5)):
                symmetric["holes"][i].update(x_mm=x, y_mm=25, diameter_mm=6)
            b = copy.deepcopy(symmetric)
            for i, y in enumerate((20, 30)):
                b["holes"][i].update(x_mm=0, y_mm=y)
            add("ambiguous-match", keep, "REVIEW", None, None, original=symmetric, other=b)
    Random(SEED).shuffle(rows)
    return rows, labels


def load_jsonl(path: Path):
    rows = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        row = json.loads(line)
        if row["id"] in rows:
            raise ValueError("Duplicate case ID")
        rows[row["id"]] = row
    return rows


def held_out(inputs: Path, answers: Path):
    """For a frozen build only. Neither notes nor answers are part of the public files."""
    data = load_jsonl(inputs)
    keys = load_jsonl(answers)
    if (
        len(data) != 48
        or data.keys() != keys.keys()
        or any(v["split"] != "test" for v in data.values())
    ):
        raise ValueError("Expected 48 test cases with matching keys")
    samples = [Sample(k, v["design_id"], v["note"], v["A"], v["B"]) for k, v in data.items()]
    return samples, {
        k: Gold(v["pattern"], v["decision"], v["requested"], v["observed"]) for k, v in keys.items()
    }
