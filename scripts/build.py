"""Stage a portable, static production tree. Run from the repository root."""

import hashlib
import json
import shutil
from pathlib import Path

OUT = Path("dist")
ASSETS = [
    "index.html",
    "mark.svg",
    "style.css",
    "app.js",
    "scene.js",
    "icons.js",
    "surface.js",
    "fonts/Inter.ttf",
    "fonts/Plex.ttf",
    "fonts/PlexBold.ttf",
    "fonts/OFLInter.txt",
    "fonts/OFLPlex.txt",
]


def main():
    paths = [
        Path("requirements.txt"),
        *sorted(Path("api").glob("*.py")),
        *(Path("web") / name for name in ASSETS),
    ]
    checksums = {}
    release = OUT / "redline"
    if release.is_symlink() or OUT.is_symlink():
        raise ValueError("Choose an ordinary dist directory.")
    for path in paths:
        target = release / path
        if not target.resolve().is_relative_to(release.resolve()):
            raise ValueError("Unexpected output path")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        checksums[path.as_posix()] = hashlib.sha256(target.read_bytes()).hexdigest()
    (release / "manifest.json").write_text(json.dumps(checksums, indent=2), encoding="utf8")
    print(f"Staged {len(paths)} files in {release}")


if __name__ == "__main__":
    main()
