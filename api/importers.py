"""Two import transports share a validation and hashing boundary."""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from .geometry import make_step
from .store import sha

LIMIT = 8 * 1024 * 1024
FILES = ("original.step", "revised.step", "request.txt")


class Header(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    project: str = Field(min_length=1, max_length=64, pattern=r"^[\w .()-]+$")
    revision: str = Field(min_length=1, max_length=20, pattern=r"^[\w.-]+$")


class Case(Header):
    note: str = Field(min_length=1, max_length=4000)


class Manifest(Header):
    sha256: dict[str, str]


def ingest(store, meta, a, b, *, sample=False):
    for label, data in zip(FILES, (a, b)):
        if not 1 <= len(data) <= LIMIT:
            raise ValueError(f"{label} must be between 1 byte and 8 MiB")
        if not data.lstrip().startswith(b"ISO-10303-21;") or not data.rstrip().endswith(
            b"END-ISO-10303-21;"
        ):
            raise ValueError(f"{label} is incomplete. Export a Part 21 STEP file.")
    # A slash is excluded by Header, so examples cannot supersede user projects.
    project = "Sample/" + meta.project if sample else meta.project
    return store.ingest(project, meta.revision, meta.note, a, b)


def read_bundle(store, folder: Path):
    def read(name, limit):
        path = folder / name
        if path.is_symlink() or path.resolve().parent != folder.resolve():
            raise ValueError(f"Use a regular file for {name}.")
        with path.open("rb") as f:
            data = f.read(limit + 1)
        if len(data) > limit:
            raise ValueError(f"{name} exceeds {limit} bytes.")
        return data

    manifest = Manifest.model_validate_json(read("ready.json", 4096))
    data = {}
    for name in FILES:
        data[name] = read(name, 16000 if name.endswith("txt") else LIMIT)
        if sha(data[name]) != manifest.sha256.get(name):
            raise ValueError(
                f"Hash mismatch for {name}. Finish copying and rewrite ready.json last."
            )
    meta = Case(
        project=manifest.project,
        revision=manifest.revision,
        note=data[FILES[2]].decode("utf-8-sig"),
    )
    return ingest(store, meta, data[FILES[0]], data[FILES[1]])


def bundle(folder, meta, a, b):
    folder.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, data in zip(FILES, (a, b, meta.note.encode())):
        (folder / name).write_bytes(data)
        hashes[name] = sha(data)
    tmp = folder / "ready.tmp"
    tmp.write_text(
        json.dumps(
            {"project": meta.project, "revision": meta.revision, "sha256": hashes}, indent=2
        ),
        encoding="utf8",
    )
    tmp.replace(folder / "ready.json")


def example(key):
    if key not in ("B", "C", "unclear", "flange"):
        raise ValueError("Choose B, C, unclear or flange.")
    note = "Enlarge the center bore from 32 to 40 mm. Keep the four mounting holes unchanged."
    project = "MP-104"
    spec = {"width_mm": 140, "length_mm": 90, "thickness_mm": 12, "corner_radius_mm": 8}
    xy = [(-52, 29), (52, 29), (-52, -29), (52, -29), (0, 0)]
    if key == "flange":
        project = "FL-220"
        spec.update(width_mm=124, length_mm=124, family="flange", corner_radius_mm=0)
        xy = [(0, 46), (-40, 23), (40, 23), (-40, -23), (40, -23), (0, -46), (0, 0)]
        note = "Set the center bore to 40 mm only."
    if key == "unclear":
        note = "Make the center bore a bit wider."
        project = "MP-104 Query"

    def build(revised):
        holes = []
        for i, (x, y) in enumerate(xy):
            size = (40 if revised else 32) if x == y == 0 else 10
            if i == 1 and revised and key == "B":
                size = 14
            holes.append({"x_mm": x, "y_mm": y, "diameter_mm": size})
        return make_step(dict(spec, holes=holes))

    return (
        Case(project=project, revision="C" if key == "C" else "B", note=note),
        build(False),
        build(True),
    )
