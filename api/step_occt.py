"""Optional independent solid validation. Import the native kernel only on demand."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory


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
        with TemporaryDirectory() as folder:
            path = Path(folder) / "solid.step"
            path.write_bytes(data)
            solids = cq.importers.importStep(str(path)).solids().vals()
        if len(solids) != 1 or not solids[0].isValid():
            raise ValueError("Invalid solid")
        measured = solids[0]
        reference = rebuild(cq, result)
        if not reference.isValid():
            raise ValueError("Failed reconstruction")
        differences = [measured.cut(reference), reference.cut(measured)]
        if not all(shape.isValid() for shape in differences):
            raise ValueError("Failed Boolean operation")
        residual = sum(abs(s.Volume()) for shape in differences for s in shape.Solids())
        error = abs(measured.Volume() - result["volume_mm3"])
        if not all(math.isfinite(v) and v <= 0.01 for v in (residual, error)):
            raise ValueError("Shape differs from its reconstruction")
        return max(residual, error, result["residual_mm3"])
    except Exception as exc:
        # Kernel exceptions may expose machine paths or untrusted STEP labels.
        raise ValueError("Open CASCADE could not verify this solid. Review the geometry.") from exc
