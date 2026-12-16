import json
import time

import pytest
from fastapi.testclient import TestClient

from api.geometry import make_step
from api.importers import bundle, example
from api.main import create_app
from api.service import Service


def wait(client, rid):
    for _ in range(200):
        row = client.get("/api/runs/" + rid).json()
        if row["state"] not in ("queued", "running"):
            return row
        time.sleep(0.05)
    raise AssertionError("Worker timeout")


def demo(client, name, **settings):
    c = client.post("/api/cases", json={"fixture": name}).json()
    run = client.post(f"/api/cases/{c['id']}/runs", json=settings).json()
    return wait(client, run["id"])


def test_demo(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        b = demo(client, "B")
        base = "/api/runs/" + b["id"]
        assert b["result"]["decision"] == "HOLD"
        assert b["result"]["findings"][0]["id"] == "H2"
        decision = dict(
            revision="B", action="correct", actor="Buyer", reason="H2 changed", draft="restore"
        )
        assert (
            client.post(base + "/reviews", json={**decision, "action": "approve"}).status_code
            == 409
        )
        review = client.post(base + "/reviews", json=decision).json()["reviews"][0]
        assert len(client.get("/api/inbox").json()) == 1
        c = demo(client, "C")
        assert c["result"]["decision"] == "PASS"
        assert (
            client.post(base + "/reviews", json={**decision, "previous": review["id"]}).status_code
            == 409
        )
        assert client.get(base + "/report.json").json()["case"]["revision"] == "B"
        assert client.get(base + "/report.pdf").content.startswith(b"%PDF")
        assert demo(client, "unclear")["result"]["decision"] == "CLARIFY"
        assert demo(client, "flange")["result"]["decision"] == "PASS"
        assert (
            demo(client, "unclear", manual="Set H5 to 40 mm.", evidence="center bore")["result"][
                "decision"
            ]
            == "REVIEW"
        )
        assert (
            client.post(
                "/api/cases", json={"fixture": "B"}, headers={"origin": "https://elsewhere.example"}
            ).status_code
            == 403
        )
    with TestClient(create_app(tmp_path)) as client:
        assert len(client.get("/api/cases").json()["cases"]) == 4
        assert client.get(base).json()["reviews"][0]["id"] == review["id"]


def test_upload_unknown_and_invalid(tmp_path):
    with TestClient(create_app(tmp_path)) as client:

        def submit(a, b, revision):
            return client.post(
                "/api/cases",
                data=dict(project="unseen", revision=revision, note="Set H1 to 9 mm."),
                files={"original": ("one.stp", a), "revised": ("two.step", b)},
            )

        def part(d):
            return make_step(
                dict(
                    width_mm=93,
                    length_mm=80,
                    corner_radius_mm=5,
                    thickness_mm=7,
                    holes=[dict(x_mm=14, y_mm=7, diameter_mm=d)],
                )
            )

        a, b = part(6), part(9)
        assert submit(a, b"not STEP", "X").status_code == 422
        for rev, data, decision in [
            ("R1", b, "PASS"),
            ("R2", b"ISO-10303-21;BAD;END-ISO-10303-21;", "REVIEW"),
        ]:
            cid = submit(a, data, rev).json()["id"]
            rid = client.post(f"/api/cases/{cid}/runs", json={}).json()["id"]
            result = wait(client, rid)["result"]
            assert result["decision"] == decision
            if rev == "R1":
                assert result["findings"][0]["after"]["diameter_mm"] == 9


def test_watch_invalid_then_correct(tmp_path):
    service = Service(tmp_path)
    folder = service.watch / "first"
    meta, a, b = example("C")
    bundle(folder, meta, a, b)
    (folder / "request.txt").write_text("partial")
    service.housekeeping()
    assert "request.txt" in service.errors["first"]
    assert not service.store.history()
    bundle(folder, meta, a, b)
    service.housekeeping()
    assert not service.errors
    assert json.loads((folder / "imported.json").read_bytes())["revision"] == "C"
    bundle(folder, meta, a, b)
    service.housekeeping()
    assert len(service.store.history()) == 1


def test_solid_difference_reports_without_clearance(tmp_path, monkeypatch):
    pytest.importorskip("cadquery")
    monkeypatch.setenv("REDLINE_KERNEL", "occt")
    shape = {
        "width_mm": 90,
        "length_mm": 70,
        "thickness_mm": 8,
        "corner_radius_mm": 0,
        "holes": [{"x_mm": 0, "y_mm": 0, "diameter_mm": 10}],
    }
    before = make_step(shape)
    shape["holes"][0]["depth_mm"] = 3
    after = make_step(shape)
    with TestClient(create_app(tmp_path)) as client:
        added = client.post(
            "/api/cases",
            data={"project": "Volume probe", "revision": "B", "note": "Do not change any holes."},
            files={"original": ("a.step", before), "revised": ("b.step", after)},
        )
        assert added.status_code == 200
        run = client.post(f"/api/cases/{added.json()['id']}/runs", json={}).json()
        record = wait(client, run["id"])
        assert record["state"] == "done"
        assert record["result"]["decision"] == "REVIEW"
        assert record["result"]["solid_difference"]["added_mm3"] > 390
        url = f"/api/runs/{run['id']}"
        assert client.get(url + "/report.pdf").content.startswith(b"%PDF")
        assert (
            client.post(
                url + "/reviews",
                json={"revision": "B", "actor": "Buyer", "action": "approve", "reason": "Test"},
            ).status_code
            == 409
        )
