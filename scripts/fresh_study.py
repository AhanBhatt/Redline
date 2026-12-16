"""Generate independent synthetic buyer notes or assemble the frozen study inputs."""

import argparse
import json
import os
from copy import deepcopy
from pathlib import Path
from random import Random

from pydantic import BaseModel, ConfigDict, Field

from api.predict import _chat, metadata

SEED = 764119
PATTERNS = ("match", "extra", "missing", "wrong", "ambiguous", "unchanged")
GOLD = ("PASS", "HOLD", "HOLD", "HOLD", "CLARIFY", "PASS")
PROMPT = """Write six realistic, distinct supplier change requests for a buyer.
Use only the supplied brief for each note. Convey every requirement in that brief and add no technical facts.
Vary word order and phrasing naturally. Use explicit mm or millimetres for values.
The target field is a FINAL diameter, never an increment. The named ID identifies one existing hole.
For ambiguous, ask for an enlargement of the stated hole, without specifying any final size.
For unchanged, explicitly request that every existing geometric feature be preserved.
Use no greetings, signatures, sample IDs or comments about the study. Return only the six notes as JSON."""


class Notes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    match: str = Field(min_length=6, max_length=400)
    extra: str = Field(min_length=6, max_length=400)
    missing: str = Field(min_length=6, max_length=400)
    wrong: str = Field(min_length=6, max_length=400)
    ambiguous: str = Field(min_length=6, max_length=400)
    unchanged: str = Field(min_length=6, max_length=400)


def designs():
    rng = Random(SEED)
    for design in range(8):
        x, y = rng.randint(40, 55), rng.randint(30, 44)
        holes = [
            {"id": f"H{i}", "x_mm": a, "y_mm": b, "diameter_mm": dia}
            for i, (a, b, dia) in enumerate(
                [(-x, y, 9), (x, y, 11), (-x, -y, 10), (x, -y, 12), (0, 0, 27)], 1
            )
        ]
        part = {
            "family": "plate",
            "width_mm": 2 * x + rng.randint(30, 42),
            "length_mm": 2 * y + rng.randint(26, 36),
            "thickness_mm": rng.randint(7, 14),
            "corner_radius_mm": rng.randint(3, 7),
            "holes": holes,
        }
        index = design % 5
        old = holes[index]["diameter_mm"]
        yield design, part, index, old, old + (3 if design % 2 == 0 else -2)


def author(folder):
    settings = metadata()
    (folder / "author.json").write_text(
        json.dumps(
            {
                "settings": settings,
                "seed": SEED,
                "prompt": PROMPT,
                "schema": Notes.model_json_schema(),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    for design, _, index, old, target in designs():
        brief = {
            "id": f"H{index + 1}",
            "initial_mm": old,
            "target_mm": target,
            "notes": {
                **{
                    k: "Set the specified hole to the target diameter. All other geometry stays as supplied."
                    for k in PATTERNS[:4]
                },
                "ambiguous": "Ask to enlarge the specified hole. The buyer has given no target yet.",
                "unchanged": "All geometry shall remain as originally supplied.",
            },
            "context": [
                "purchasing note",
                "supplier reply",
                "shop floor instruction",
                "work order change",
            ][design % 4],
        }
        notes = _chat(PROMPT, Notes, brief)
        (folder / f"notes-{design}.json").write_text(
            notes.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )


def assemble(folder):
    records = []
    for design, part, index, _, target in designs():
        notes = Notes.model_validate_json((folder / f"notes-{design}.json").read_bytes())
        hole = part["holes"][index]["id"]
        extra = part["holes"][(index + 1) % 5]["id"]
        for pattern, expected in zip(PATTERNS, GOLD):
            candidate = deepcopy(part)
            observed = {}
            requested = {hole: target}
            if pattern in {"match", "extra", "wrong", "ambiguous"}:
                observed[hole] = target if pattern != "wrong" else target + 1
            if pattern == "extra":
                observed[extra] = part["holes"][(index + 1) % 5]["diameter_mm"] + 2
            if pattern == "unchanged":
                requested = {}
            if pattern == "ambiguous":
                requested = None
            for feature in candidate["holes"]:
                if feature["id"] in observed:
                    feature["diameter_mm"] = observed[feature["id"]]
            case = {
                "design_id": f"R{design}",
                "split": "test",
                "A": part,
                "B": candidate,
                "note": getattr(notes, pattern).strip(),
            }
            answer = {
                "pattern": pattern,
                "decision": expected,
                "requested": requested,
                "observed": observed,
            }
            records.append((case, answer))
    Random(SEED).shuffle(records)
    for index, file in enumerate(("inputs.jsonl", "answers.jsonl")):
        with (folder / file).open("x", encoding="utf-8", newline="\n") as out:
            for i, row in enumerate(records, 1):
                out.write(json.dumps({"id": f"RL-{i:03}", **row[index]}, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["author", "assemble"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.stage == "author":
        if not os.getenv("REDLINE_MODEL"):
            parser.error("Configure a local authoring model")
        args.folder.mkdir(parents=True, exist_ok=True)
        author(args.folder)
    else:
        assemble(args.folder)


if __name__ == "__main__":
    main()
