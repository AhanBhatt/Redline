"""Create the independent plate revision study. Run with Python 3.9 or later."""

from collections import Counter
from copy import deepcopy
import json
from math import hypot
from pathlib import Path
from random import Random


HERE = Path(__file__).resolve().parent
PATTERNS = {
    "match": "PASS",
    "extra": "HOLD",
    "missing": "HOLD",
    "wrong": "HOLD",
    "ambiguous": "CLARIFY",
    "unchanged": "PASS",
}

# Each request is paired with the requested and delivered final diameters.
# Empty mappings mean no size changes. None means the buyer left the size open.
STUDY = [
    (
        "P427", (144, 104, 10, 51, 32, 8, 28),
        [
            ("match", "Please open up H1 to 10 mm diameter.", {"H1": 10}, {"H1": 10}),
            ("extra", "Can we get a 32 mm center bore?", {"H5": 32}, {"H5": 32, "H3": 9}),
            ("missing", "We need the back right hole to be 9 mm across.", {"H2": 9}, {}),
            ("wrong", "Make H4 a 10.5 mm hole please.", {"H4": 10.5}, {"H4": 10}),
            ("ambiguous", "Could you give us a little more clearance in H3?", None, {"H3": 9}),
            ("unchanged", "Please keep all the holes at their current sizes.", {}, {}),
        ],
    ),
    (
        "P518", (165, 115, 12, 58, 39, 10, 32),
        [
            ("match", "Bring the diameter of the center hole down to 30 mm.", {"H5": 30}, {"H5": 30}),
            ("extra", "H2 needs to be Ø11 mm on this order.", {"H2": 11}, {"H2": 11, "H1": 11}),
            ("missing", "Please reduce H4 to 8.5 mm diameter.", {"H4": 8.5}, {}),
            ("wrong", "I'd like a 12 mm diameter on the front left mounting hole.", {"H3": 12}, {"H3": 11}),
            ("ambiguous", "H1 is too large. Please size it down a bit.", None, {}),
            ("unchanged", "We're happy with this plate as drawn. No changes please.", {}, {}),
        ],
    ),
    (
        "P903", (150, 98, 9, 54, 31, 9, 30),
        [
            ("match", "Could you make the front right hole 11 mm in diameter?", {"H4": 11}, {"H4": 11}),
            ("extra", "Please revise H3 to a diameter of 8 mm.", {"H3": 8}, {"H3": 8, "H5": 28}),
            ("missing", "For this run, use a 10 mm hole at H1.", {"H1": 10}, {}),
            ("wrong", "We'd like H5 opened out to 33 mm.", {"H5": 33}, {"H5": 32}),
            ("ambiguous", "Please make the back right mounting hole a little wider.", None, {"H2": 10}),
            ("unchanged", "Leave the dimensions exactly as they are for this batch.", {}, {}),
        ],
    ),
    (
        "P685", (180, 108, 14, 67, 33, 12, 34),
        [
            ("match", "Change the back right mounting hole to 10.5 mm diameter.", {"H2": 10.5}, {"H2": 10.5}),
            ("extra", "Can you take H1 down to 9 mm?", {"H1": 9}, {"H1": 9, "H4": 9}),
            ("missing", "The new diameter for H5 is 28 mm.", {"H5": 28}, {}),
            ("wrong", "Please use Ø10 mm for H3 on the next lot.", {"H3": 10}, {"H3": 9.5}),
            ("ambiguous", "We need a smaller hole at H4. Can you adjust it?", None, {}),
            ("unchanged", "Keep the plate unchanged for our repeat order.", {}, {}),
        ],
    ),
    (
        "P364", (138, 92, 8, 50, 29, 8.5, 26),
        [
            ("match", "For H3, please go with a 9.5 mm diameter.", {"H3": 9.5}, {"H3": 9.5}),
            ("extra", "We'd like the front right mounting hole enlarged to 10 mm.", {"H4": 10}, {"H4": 10, "H2": 10}),
            ("missing", "Can you bump the diameter of H2 up to 9 mm?", {"H2": 9}, {}),
            ("wrong", "Please drill H1 to 11 mm.", {"H1": 11}, {"H1": 10.5}),
            ("ambiguous", "The center opening needs to be bigger for our new fitting.", None, {"H5": 30}),
            ("unchanged", "No edits needed. Please use the existing hole diameters.", {}, {}),
        ],
    ),
    (
        "P742", (158, 120, 11, 57, 40, 11, 31),
        [
            ("match", "Please increase the bore at H5 to 34 mm.", {"H5": 34}, {"H5": 34}),
            ("extra", "The hole at the back left should measure 10 mm in diameter.", {"H1": 10}, {"H1": 10, "H5": 30}),
            ("missing", "Let's make H3 a 12 mm hole.", {"H3": 12}, {}),
            ("wrong", "Could we have a 9 mm diameter at H2?", {"H2": 9}, {"H2": 10}),
            ("ambiguous", "Could you narrow the front right hole a little?", None, {}),
            ("unchanged", "Use the same plate we ordered last time without any changes.", {}, {}),
        ],
    ),
    (
        "P159", (172, 100, 13, 68, 32, 10.5, 29),
        [
            ("match", "Our only change is a 9 mm diameter for H4.", {"H4": 9}, {"H4": 9}),
            ("extra", "Please increase H2 to 12 mm in diameter.", {"H2": 12}, {"H2": 12, "H3": 12}),
            ("missing", "We want a 30 mm opening in the middle of the plate.", {"H5": 30}, {}),
            ("wrong", "Can you change the back left hole to Ø8.5 mm?", {"H1": 8.5}, {"H1": 8}),
            ("ambiguous", "Please open up H3 a touch.", None, {"H3": 11}),
            ("unchanged", "All five holes are fine as is. Leave them alone.", {}, {}),
        ],
    ),
    (
        "P876", (154, 112, 10, 53, 37, 9.5, 33),
        [
            ("match", "We need a 10 mm diameter for the front left hole.", {"H3": 10}, {"H3": 10}),
            ("extra", "Please shrink the center hole to 28 mm.", {"H5": 28}, {"H5": 28, "H4": 9}),
            ("missing", "Would you raise the H1 bore diameter to 11 mm?", {"H1": 11}, {}),
            ("wrong", "H4 should be 8 mm in diameter for this version.", {"H4": 8}, {"H4": 8.5}),
            ("ambiguous", "We'd prefer a slightly larger diameter for H2.", None, {}),
            ("unchanged", "Please proceed with the original design unchanged.", {}, {}),
        ],
    ),
]


def make_plate(width, length, thickness, x, y, mount, center):
    assert 135 <= width <= 180 and 90 <= length <= 120 and 8 <= thickness <= 14
    assert x > 0 and y > 0 and 8 <= mount <= 12 and 26 <= center <= 34
    holes = []
    for index, (cx, cy) in enumerate([(-x, y), (x, y), (-x, -y), (x, -y), (0, 0)], 1):
        holes.append(dict(id=f"H{index}", x_mm=cx, y_mm=cy, diameter_mm=center if index == 5 else mount))
    return dict(width_mm=width, length_mm=length, thickness_mm=thickness, corner_radius_mm=8, holes=holes)


def validate_plate(plate):
    r = plate["corner_radius_mm"]
    for i, hole in enumerate(plate["holes"]):
        x, y, d = (hole[key] for key in ("x_mm", "y_mm", "diameter_mm"))
        assert 26 <= d <= 34 if hole["id"] == "H5" else 8 <= d <= 12
        # The entire bore lies within the rectangle inset by the corner radius.
        assert abs(x) + d / 2 <= plate["width_mm"] / 2 - r
        assert abs(y) + d / 2 <= plate["length_mm"] / 2 - r
        for other in plate["holes"][:i]:
            distance = hypot(x - other["x_mm"], y - other["y_mm"])
            assert distance - (d + other["diameter_mm"]) / 2 >= 8


def generate():
    assert len(STUDY) == len({spec for _, spec, _ in STUDY}) == len({p for p, _, _ in STUDY}) == 8
    cases = []
    for design, dimensions, requests in STUDY:
        a = make_plate(*dimensions)
        validate_plate(a)
        assert Counter(row[0] for row in requests) == Counter(PATTERNS.keys())
        for pattern, note, requested, observed in requests:
            b = deepcopy(a)
            for hole in b["holes"]:
                if hole["id"] in observed:
                    hole["diameter_mm"] = observed[hole["id"]]
            validate_plate(b)
            delta = {
                new["id"]: new["diameter_mm"] for old, new in zip(a["holes"], b["holes"])
                if new["diameter_mm"] != old["diameter_mm"]
            }
            assert delta == observed
            if pattern == "ambiguous":
                assert requested is None
            elif pattern == "unchanged":
                assert requested == observed == {}
            else:
                assert len(requested) == 1
                (target, diameter), = requested.items()
                intended = deepcopy(a)
                bore = next(h for h in intended["holes"] if h["id"] == target)
                assert bore["diameter_mm"] != diameter
                bore["diameter_mm"] = diameter
                validate_plate(intended)
                if pattern == "match":
                    assert observed == requested
                elif pattern == "extra":
                    assert len(observed) == 2 and observed[target] == diameter
                elif pattern == "missing":
                    assert not observed
                elif pattern == "wrong":
                    assert observed.keys() == requested.keys() and observed[target] != diameter
            payload = dict(design_id=design, split="test", note=note, A=a, B=b)
            key = dict(pattern=pattern, requested=requested, observed=observed, decision=PATTERNS[pattern])
            cases.append((payload, key))
    assert len(cases) == len({p["note"] for p, _ in cases}) == 48
    assert Counter(k["decision"] for _, k in cases) == Counter(PASS=16, HOLD=24, CLARIFY=8)
    Random(620477).shuffle(cases)
    for column, name in enumerate(("inputs.jsonl", "answers.jsonl")):
        with (HERE / name).open("w", encoding="utf-8", newline="\n") as output:
            for i, pair in enumerate(cases, 1):
                row = {"id": f"B{i:03}", **pair[column]}
                output.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    generate()
