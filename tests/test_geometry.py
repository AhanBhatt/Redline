"""Geometry contracts tested through STEP bytes, independent of request parsing."""

import copy
import math
import random
import re

import pytest

from api.geometry import correspond, extract, make_step
from api.step_reader import _caps, _Graph
from api.step_residual import xor_area


def hole(x, y, diameter):
    return dict(x_mm=x, y_mm=y, diameter_mm=diameter)


def plate():
    return dict(
        family="plate",
        width_mm=140,
        length_mm=90,
        thickness_mm=12,
        corner_radius_mm=8,
        holes=[hole(x, y, 10) for x in (-52, 52) for y in (-29, 29)] + [hole(0, 0, 32)],
    )


def test_mp104_measurements():
    spec = plate()
    a = extract(make_step(spec))
    spec["holes"][-1]["diameter_mm"] = 40
    c = extract(make_step(spec))
    spec["holes"][3]["diameter_mm"] = 14
    b = extract(make_step(spec))
    assert a["volume_mm3"] - b["volume_mm3"] == pytest.approx(2016 * math.pi)
    assert b["holes"][1] == dict(id="H2", x_mm=52, y_mm=29, diameter_mm=14)
    assert b["holes"][-1] == dict(id="H5", x_mm=0, y_mm=0, diameter_mm=40)
    assert c["holes"][:-1] == a["holes"][:-1]
    assert max(p["residual_mm3"] for p in (a, b, c)) < 1e-6


def test_volume_evidence_when_hole_matching_cannot_clear_a_part(tmp_path, monkeypatch):
    pytest.importorskip("cadquery")
    from api.store import sha
    from api.worker import measure

    model = plate()
    original = make_step(model)
    model["holes"][0]["depth_mm"] = 4
    revised = make_step(model)
    digests = [sha(data) for data in (original, revised)]
    for key, data in zip(digests, (original, revised)):
        (tmp_path / key).write_bytes(data)
    monkeypatch.setenv("REDLINE_KERNEL", "occt")
    evidence = measure(tmp_path, digests)
    assert evidence["review_reason"].startswith("Revised")
    assert "matches" not in evidence
    diff = evidence["solid_difference"]
    assert diff["removed_mm3"] == pytest.approx(0, abs=1e-6)
    assert diff["added_mm3"] == pytest.approx(8 * math.pi * 25)


def test_anonymous_faces_holes_and_entity_numbers_can_change():
    spec = plate()
    original = extract(make_step(spec))
    spec["holes"].reverse()
    for h in spec["holes"]:
        h["id"] = "ignored"
    data = make_step(spec)
    shell = re.search(rb"CLOSED_SHELL\('',\(([^)]+)\)\)", data)[1]
    data = data.replace(shell, b",".join(reversed(shell.split(b","))))
    header, records = data.split(b"DATA;\n")
    lines = records.split(b"ENDSEC;")[0].splitlines()
    random.Random(173).shuffle(lines)
    revised = header + b"DATA;\n" + b"\n".join(lines) + b"\nENDSEC;\nEND-ISO-10303-21;"
    revised = re.sub(rb"#(\d+)", lambda m: b"#%d" % (int(m[1]) + 900), revised)
    revised = revised.replace(b"'Part'", b"'H1; #5=FAKE(); /* noise */'")
    assert extract(revised) == original


def test_equal_volume_exchange_and_renumbered_features():
    spec = plate()
    spec["holes"][0]["diameter_mm"] = 12
    a = extract(make_step(spec))
    spec["holes"][0]["diameter_mm"] = 10
    spec["holes"][1]["diameter_mm"] = 12
    b = extract(make_step(spec))
    b["holes"].reverse()
    for h in b["holes"]:
        h.pop("id")
    assert a["volume_mm3"] == pytest.approx(b["volume_mm3"])
    changes = {
        r["id"]: r["after"]["diameter_mm"] for r in correspond(a, b) if r["before"] != r["after"]
    }
    assert changes == {"H1": 12, "H3": 10}


def test_shift_change_add_remove_and_center_identity():
    a = extract(make_step(plate()))
    spec = plate()
    spec["holes"][3].update(x_mm=53.5, y_mm=30, diameter_mm=10.0015)
    spec["holes"].append(hole(0, 33, 6))
    b = extract(make_step(spec))
    rows = correspond(a, b)
    assert rows[1]["id"] == "H2" and rows[1]["after"] == dict(id="H2", **spec["holes"][3])
    assert rows[4]["before"] == rows[4]["after"]
    assert rows[5]["before"] is None and rows[5]["id"] == "H6"
    reverse = correspond(b, a)
    assert reverse[0]["after"] is None


def test_ambiguous_moves_and_replacements():
    spec = dict(plate(), holes=[hole(-5, 25, 6), hole(5, 25, 6)])
    a = extract(make_step(spec))
    spec["holes"] = [hole(0, 20, 6), hole(0, 30, 6)]
    with pytest.raises(ValueError, match="Ambiguous"):
        correspond(a, extract(make_step(spec)))
    spec["holes"] = [hole(0, -20, 6), hole(0, -30, 6)]
    with pytest.raises(ValueError, match="replacements"):
        correspond(a, extract(make_step(spec)))
    with pytest.raises(ValueError, match="envelope"):
        correspond(a, extract(make_step(dict(spec, width_mm=144))))


def test_flange_without_holes_and_rigid_rotation():
    spec = dict(plate(), family="flange", length_mm=140, corner_radius_mm=0, holes=[])
    disk = extract(make_step(spec))
    assert disk["family"] == "flange" and disk["volume_mm3"] == pytest.approx(12 * math.pi * 70**2)
    spec["holes"] = [hole(x, 0, 6) for x in (-30, 30)]
    a = extract(make_step(spec))
    spec["holes"] = [hole(x * math.cos(0.05), x * math.sin(0.05), 6) for x in (-30, 30)]
    with pytest.raises(ValueError, match="rotation"):
        correspond(a, extract(make_step(spec)))


@pytest.mark.parametrize(
    "holes,reason",
    [
        ([dict(hole(0, 0, 10), depth_mm=4)], "blind"),
        ([hole(0, 0, 12), hole(6, 0, 12)], "Overlapping"),
        ([hole(66, 41, 8)], "intersects"),
    ],
)
def test_unsupported_openings(holes, reason):
    with pytest.raises(ValueError, match=reason):
        extract(make_step(dict(plate(), holes=holes)))


@pytest.mark.parametrize(
    "old,new",
    [
        (b".MILLI.", b".CENTI."),
        (b"AUTOMOTIVE_DESIGN", b"UNRECOGNIZED"),
        (b"HEADER;", b"HEADER;DATA;"),
        (b"PRODUCT_DEFINITION_SHAPE", b"UNKNOWN_SHAPE"),
        (b"FACE_BOUND(", b"FACE_OUTER_BOUND("),
        (b"=(LENGTH_UNIT()", b"=INVALID(LENGTH_UNIT()"),
        (b"=(GEOMETRIC_REPRESENTATION_CONTEXT", b"=INVALID(GEOMETRIC_REPRESENTATION_CONTEXT"),
        (b"LENGTH_MEASURE(1.E-07)", b"LENGTH_MEASURE(0.02)"),
        (b"CYLINDRICAL_SURFACE", b"CONICAL_SURFACE"),
        (b"MANIFOLD_SOLID_BREP", b"BREP_WITH_VOIDS"),
        (b"ENDSEC;\nEND-ISO", b"#99999=MANIFOLD_SOLID_BREP('',#1);\nENDSEC;\nEND-ISO"),
        (b"ENDSEC;\nEND-ISO", b"#1=DIRECTION('',(1.,0.,0.));\nENDSEC;\nEND-ISO"),
        (b"EDGE_LOOP", b"POLY_LOOP"),
        (b"END-ISO-10303-21;", b""),
    ],
)
def test_invalid_or_unknown_geometry(old, new):
    data = make_step(plate())
    assert old in data
    with pytest.raises(ValueError):
        extract(data.replace(old, new, 1))


def test_wall_radius_must_agree_with_actual_rims():
    data = make_step(plate())
    wrong = re.sub(rb"(CYLINDRICAL_SURFACE\('',#\d+,)5\.", rb"\g<1>6.", data, count=1)
    with pytest.raises(ValueError, match="Cylinder"):
        extract(wrong)


def test_boolean_residual_detects_equal_area_displacement():
    spec = dict(plate(), holes=[hole(5, 0, 8)])
    cap, _ = _caps(_Graph(make_step(spec)).shell())
    assert xor_area(cap, 140, 90, 8, [((5, 0), 4)]) == pytest.approx(0, abs=1e-8)
    assert xor_area(cap, 140, 90, 8, [((-5, 0), 4)]) > 95


def test_kernel_misconfiguration_stops_analysis(monkeypatch):
    monkeypatch.setenv("REDLINE_KERNEL", "typo")
    with pytest.raises(ValueError, match="kernel"):
        extract(make_step(plate()))


def test_bidirectional_cadquery_interoperability(monkeypatch, tmp_path):
    cq = pytest.importorskip("cadquery")
    from api.step_occt import rebuild, verify

    monkeypatch.setenv("REDLINE_KERNEL", "occt")
    spec = plate()
    data = make_step(spec)
    original = extract(data)
    assert original["validation"] == "occt"
    path = tmp_path / "independent.step"
    cq.exporters.export(rebuild(cq, spec), str(path))
    external = extract(path.read_bytes())
    assert all(row["before"] == row["after"] for row in correspond(original, external))
    changed = copy.deepcopy(original)
    changed["holes"][0]["diameter_mm"] += 1
    with pytest.raises(ValueError, match="Open CASCADE"):
        verify(data, changed)
