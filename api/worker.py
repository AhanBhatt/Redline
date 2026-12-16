"""Discard the CAD process after each job, including on native crash or timeout."""

import json
import sys
from pathlib import Path

from .geometry import correspond, extract
from .store import sha


def measure(folder, digests):
    parts = []
    for name, digest in zip(("Original", "Revised"), digests):
        data = (Path(folder) / digest).read_bytes()
        if sha(data) != digest:
            raise ValueError(f"{name} STEP bytes changed after import.")
        try:
            parts.append(extract(data))
        except ValueError as e:
            raise ValueError(f"{name} · {e}") from e
    return {"original": parts[0], "revised": parts[1], "matches": correspond(*parts)}


if __name__ == "__main__":
    try:
        result = measure(sys.argv[1], sys.argv[2:])
    except ValueError as e:
        result = {"error": str(e)[:500]}
    except ImportError:
        result = {"error": "CAD kernel unavailable. Check the kernel dependencies."}
    print(json.dumps(result, allow_nan=False))
