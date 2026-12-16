"""Optional independent solid validation. Import the native kernel only on demand."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory

from .step_reader import _Graph


def _solid(cq, data):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "solid.step"
        path.write_bytes(data)
        solids = cq.importers.importStep(str(path)).solids().vals()
    if len(solids) != 1 or not solids[0].isValid():
        raise ValueError("Expected one valid manifold solid")
    return solids[0]


def _difference(a, b):
    diff = a.cut(b)
    if not diff.isValid():
        raise ValueError("Failed Boolean operation")
    volume = sum(abs(s.Volume()) for s in diff.Solids())
    if not math.isfinite(volume):
        raise ValueError("Invalid Boolean volume")
    return volume


def compare_solids(original, revised):
    """Compare single millimetre solids without asserting feature correspondence."""
    import cadquery as cq

    try:
        for data in (original, revised):
            _Graph(data).face_refs()  # Validate explicit units and direct representation.
        a, b = (_solid(cq, data) for data in (original, revised))
        removed, added = _difference(a, b), _difference(b, a)
        va, vb = a.Volume(), b.Volume()
        if not all(math.isfinite(v) and v > 0 for v in (va, vb)):
            raise ValueError("Invalid input volume")
        # The two independent common-volume estimates must agree before we
        # report material volumes. The relative term scales for large solids.
        limit = max(0.01, 1e-7 * max(va, vb))
        if removed > va + limit or added > vb + limit or abs((va - removed) - (vb - added)) > limit:
            raise ValueError("Inconsistent Boolean volumes")
        return {
            "kernel": "occt",
            "original_mm3": va,
            "revised_mm3": vb,
            "removed_mm3": removed,
            "added_mm3": added,
        }
    except Exception as exc:
        raise ValueError("Open CASCADE could not compare both solid volumes.") from exc


def rebuild(cq, part):
    t = part["thickness_mm"]
    wp = cq.Workplane("XY")
    if part["family"] == "flange":
        shape = wp.circle(part["width_mm"] / 2).extrude(t)
    else:
        shape = wp.box(part["width_mm"], part["length_mm"], t, centered=(True, True, False))
        if part["corner_radius_mm"]:
            shape = shape.edges("|Z").fillet(part["corner_radius_mm"])
    for hole in part["holes"]:
        tool = (
            cq.Workplane("XY", origin=(hole["x_mm"], hole["y_mm"], -1))
            .circle(hole["diameter_mm"] / 2)
            .extrude(t + 2)
        )
        shape = shape.cut(tool)
    return shape.solids().val()


def verify(data: bytes, result: dict) -> float:
    import cadquery as cq

    try:
        measured = _solid(cq, data)
        reference = rebuild(cq, result)
        if not reference.isValid():
            raise ValueError("Failed reconstruction")
        residual = _difference(measured, reference) + _difference(reference, measured)
        error = abs(measured.Volume() - result["volume_mm3"])
        if not all(math.isfinite(v) and v <= 0.01 for v in (residual, error)):
            raise ValueError("Shape differs from its reconstruction")
        return max(residual, error, result["residual_mm3"])
    except Exception as exc:
        # Kernel exceptions may expose machine paths or untrusted STEP labels.
        raise ValueError("Open CASCADE could not verify this solid. Review the geometry.") from exc
