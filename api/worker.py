"""Discard the CAD process after each job, including on native crash or timeout."""

import json
import os
import sys
from pathlib import Path

from .geometry import correspond, extract
from .store import sha


def measure(folder, digests):
    inputs = []
    for name, digest in zip(("Original", "Revised"), digests):
        data = (Path(folder) / digest).read_bytes()
        if sha(data) != digest:
            raise ValueError(f"{name} STEP bytes changed after import.")
        inputs.append(data)
    label = ""
    try:
        parts = []
        for label, data in zip(("Original · ", "Revised · "), inputs):
            parts.append(extract(data))
        label = ""
        return {"original": parts[0], "revised": parts[1], "matches": correspond(*parts)}
    except ValueError as exc:
        if os.getenv("REDLINE_KERNEL") == "occt":
            from .step_occt import compare_solids

            try:
                volume = compare_solids(*inputs)
            except ValueError:
                pass
            else:
                return {"review_reason": label + str(exc), "solid_difference": volume}
        raise ValueError(label + str(exc)) from exc


if __name__ == "__main__":
    try:
        result = measure(sys.argv[1], sys.argv[2:])
    except ValueError as e:
        result = {"error": str(e)[:500]}
    except ImportError:
        result = {"error": "CAD kernel unavailable. Check the kernel dependencies."}
    print(json.dumps(result, allow_nan=False))
