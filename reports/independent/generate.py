"""Generate the independent supplier notes and answer key with Python 3."""

from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
from random import Random


ROOT = Path(__file__).resolve().parent
SEED = 8394172
PATTERNS = ("match", "extra", "missing", "wrong", "ambiguous", "unchanged")
DECISIONS = dict(zip(PATTERNS, ("PASS", "HOLD", "HOLD", "HOLD", "CLARIFY", "PASS")))
FEATURES = ("H1", "H2", "H3", "H4", "H5")

# Each row is one independent set of six alternatives for a single part.
# The feature number is provided only where the note specifies a unique edit.
NOTES = (
    (
        (3, "Please finish the front left hole to Ø{d} mm. Keep the drill location as drawn."),
        (5, "The sleeve changed. We need a {d} mm diameter on the center bore now."),
        (1, "On the next run, change H1 from Ø{a} mm to Ø{d} mm."),
        (4, "Set the backplate's front right mounting hole to {d} mm dia."),
        (None, "One of the back holes needs a 9.75 mm diameter for the new pin. I'll confirm which side."),
        (None, "We checked the fit on the sample. Please keep all dimensions exactly as drawn."),
    ),
    (
        (2, "H2 should be {d} mm in diameter for the replacement bushing."),
        (1, "Make the back left mounting hole Ø{d} mm. All other features stay as released."),
        (4, "The print still shows Ø{a} mm at H4. Please revise that to Ø{d} mm."),
        (5, "Machine the centre bore to a finished diameter of {d} mm."),
        (None, "Can you open up H3 a little for assembly clearance?"),
        (None, "Use the current print as is, including all five hole sizes. No changes for this batch."),
    ),
    (
        (5, "For this order only, take the diameter of H5 to {d} mm."),
        (3, "Front left fixing hole needs to finish at {d} mm diameter after coating."),
        (2, "Please {change} the back right hole diameter to {d} mm."),
        (1, "Our fixture drawing now calls for H1 at Ø{d} mm. Please update the plate to suit."),
        (None, "We're between 30.25 mm and 31.75 mm for the center bore diameter. Can you revise the model?"),
        (None, "Disregard my earlier change request. Cut the plate to the original dimensions throughout."),
    ),
    (
        (4, "Only H4 needs attention this time. Make it a {d} mm diameter hole."),
        (2, "Revise the hole at the back right to Ø{d} mm and leave the rest alone."),
        (5, "The new shaft takes a Ø{d} mm central bore. Please make that change before machining."),
        (3, "Looking at the plate from above, the front left hole should be {d} mm in diameter."),
        (None, "Please take the hole on the right to Ø10.25 mm for the pilot build."),
        (None, "Repeat the last build without any dimensional changes. Keep the hole pattern and sizes the same."),
    ),
    (
        (1, "Use Ø{d} mm in place of Ø{a} mm for the hole at the back left."),
        (4, "For the first article, change the diameter of H4 to {d} mm."),
        (3, "Please drill H3 to {d} mm diameter and keep it on the existing center."),
        (2, "We need a {d} mm diameter mounting hole in the back right corner of the plate."),
        (None, "Adjust H1 to suit the new locating pin. We don't have a confirmed pin size yet."),
        (None, "Leave the plate geometry unchanged for this release. The existing bore and mounting holes are good."),
    ),
    (
        (3, "Can you {change} the diameter of H3 to {d} mm for the next lot?"),
        (5, "Please update the center hole, H5, to Ø{d} mm before you send the revised file."),
        (1, "The back left hole is the only one we're revising. Its final diameter should be {d} mm."),
        (4, "At the front right, replace the Ø{a} mm hole with a Ø{d} mm hole at the same coordinates."),
        (None, "Change the diameter of the front mounting hole to 8.75 mm."),
        (None, "We've signed off on the current part. Hold every dimension at its original value."),
    ),
    (
        (2, "Please size the back right mounting hole for a finished diameter of {d} mm."),
        (1, "H1 needs to be Ø{d} mm on the production parts. That's the only edit."),
        (4, "Can you make the front right hole {d} mm in diameter for the revised bracket?"),
        (5, "Bring the bore through the middle of the plate to Ø{d} mm."),
        (None, "H2 needs a different drill size. Can you use the one we discussed on the call?"),
        (None, "Keep the part as originally dimensioned, right down to the five hole diameters."),
    ),
    (
        (5, "We settled on {d} mm for the diameter of the center bore. Please update the drawing."),
        (3, "Change the front left hole (H3) to a diameter of {d} mm on this revision."),
        (2, "Please put a Ø{d} mm hole at H2 instead of the current Ø{a} mm."),
        (1, "The hole in the back left corner should now finish at Ø{d} mm."),
        (None, "Please make one of the mounting holes on the left Ø11.25 mm for the dowel."),
        (None, "No rework required. Preserve the full plate and all holes exactly as modeled."),
    ),
)


def limits(feature):
    return (26, 36) if feature == "H5" else (8, 12)


def make_plate(rng):
    w, l = rng.randint(135, 180), rng.randint(90, 120)
    x, y = w / 2 - rng.randint(16, 22), l / 2 - rng.randint(16, 22)
    centers = ((-x, y), (x, y), (-x, -y), (x, -y), (0, 0))
    return {
        "width_mm": w, "length_mm": l, "thickness_mm": rng.randint(8, 14),
        "corner_radius_mm": 8,
        "holes": [
            {"id": f, "x_mm": cx, "y_mm": cy, "diameter_mm": rng.randint(*limits(f))}
            for f, (cx, cy) in zip(FEATURES, centers)
        ],
    }


def alternative(rng, feature, old, excluded=None):
    low, high = limits(feature)
    options = [i / 2 for i in range(2 * low, 2 * high + 1)
               if i / 2 not in (old, excluded) and abs(i / 2 - old) <= 2]
    return rng.choice(options)


def diameters(plate):
    return {h["id"]: h["diameter_mm"] for h in plate["holes"]}


def make_case(rng, design_id, a, pattern, spec, ambiguous_edit):
    number, note = spec
    original = diameters(a)
    requested, edits = {}, {}
    if number is not None:
        feature = f"H{number}"
        old = original[feature]
        target = alternative(rng, feature, old)
        note = note.format(a=f"{old:g}", d=f"{target:g}",
                           change="increase" if target > old else "reduce")
        requested[feature] = target
        if pattern in ("match", "extra"):
            edits[feature] = target
        if pattern == "extra":
            other = rng.choice([f for f in FEATURES if f != feature])
            edits[other] = alternative(rng, other, original[other])
        if pattern == "wrong":
            edits[feature] = alternative(rng, feature, old, target)
    elif pattern == "ambiguous":
        requested = None
        if ambiguous_edit:
            feature, size = ambiguous_edit
            edits[feature] = size

    b = deepcopy(a)
    for hole in b["holes"]:
        if hole["id"] in edits:
            hole["diameter_mm"] = edits[hole["id"]]
    observed = {f: v for f, v in diameters(b).items() if original[f] != v}
    assert observed == edits
    assert all(limits(f)[0] <= v <= limits(f)[1] for f, v in observed.items())
    if pattern == "ambiguous":
        assert requested is None
    elif pattern == "unchanged":
        assert requested == observed == {}
    else:
        assert len(requested) == 1 and target != old
        if pattern == "match":
            assert requested == observed
        elif pattern == "extra":
            assert len(observed) == 2 and requested.items() < observed.items()
        elif pattern == "missing":
            assert not observed
        elif pattern == "wrong":
            assert requested.keys() == observed.keys() and observed != requested
    case = dict(design_id=design_id, split="test", note=note, A=a, B=b)
    answer = dict(pattern=pattern, requested=requested, observed=observed,
                  decision=DECISIONS[pattern])
    return case, answer


def main():
    rng = Random(SEED)
    pairs = []
    shapes = set()
    guesses = (("H2", 9.75), None, ("H5", 30.25), None,
               None, ("H3", 8.75), None, ("H1", 11.25))
    for i, row in enumerate(NOTES):
        plate = make_plate(rng)
        shape = (plate["width_mm"], plate["length_mm"], plate["thickness_mm"])
        assert shape not in shapes
        shapes.add(shape)
        assert len(row) == len(PATTERNS)
        for pattern, spec in zip(PATTERNS, row):
            pairs.append(make_case(rng, f"PL-{i+1:02d}", plate, pattern, spec, guesses[i]))
    rng.shuffle(pairs)
    assert len({case["note"] for case, _ in pairs}) == len(pairs) == 48
    assert Counter(a["pattern"] for _, a in pairs) == {p: 8 for p in PATTERNS}
    assert Counter(a["decision"] for _, a in pairs) == {"PASS": 16, "HOLD": 24, "CLARIFY": 8}
    for index, name in enumerate(("inputs.jsonl", "answers.jsonl")):
        with (ROOT / name).open("w", encoding="utf-8", newline="\n") as stream:
            for i, pair in enumerate(pairs, 1):
                record = {"id": f"SN-{i:03d}", **pair[index]}
                stream.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
