import hashlib
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

import pytest

from api.geometry import correspond, extract, make_step
from eval.compare import changed, workload
from eval.run import benchmark, observation
from eval.score import score, timing
from eval.suites import Gold, load_jsonl, standard, stress


@pytest.mark.parametrize("suite,count", [("dev", 4), ("validation", 5), ("stress", 2)])
def test_archived_scores_match_ordered_step_inputs(suite, count):
    samples, keys = stress() if suite == "stress" else standard(suite)
    checks = []
    for case in samples:
        digest = hashlib.sha256()
        for field in (*case.export(make_step), case.note.encode("utf-8")):
            digest.update(len(field).to_bytes(8, "big"))
            digest.update(field)
        checks.append((case.uid, digest.hexdigest()))
    reports = sorted((Path(__file__).resolve().parents[1] / "reports").glob(f"{suite}-*.json"))
    assert len(reports) == count
    sources = set()
    for path in reports:
        report = json.loads(path.read_text(encoding="utf-8"))
        sources.add(report["settings"]["source_sha256"])
        rows = report["predictions"]
        assert [(r["id"], r["input_sha256"]) for r in rows] == checks
        assert (
            report["summary"]["inputs_sha256"]
            == hashlib.sha256(b"".join(bytes.fromhex(digest) for _, digest in checks)).hexdigest()
        )
        for name, value in score(keys, rows).items():
            assert report["summary"][name] == value
    assert len(sources) == 1


def test_suite_boundaries():
    groups = set()
    for split, count in (("dev", 24), ("validation", 8)):
        cases, keys = standard(split)
        assert (cases, keys) == standard(split)
        designs = {c.design for c in cases}
        assert len(cases) == 6 * count == len(keys)
        assert len(designs) == count and not designs & groups
        assert set(Counter(t.pattern for t in keys.values()).values()) == {count}
        groups.update(designs)
    with pytest.raises(ValueError):
        standard("test")


def test_stress_geometry():
    cases, keys = stress()
    assert len(cases) == len(keys) == 72
    assert {s.a["family"] for s in cases} == {"plate", "flange"}
    for sample in cases:
        a, b = sample.export(make_step)
        truth = keys[sample.uid]
        if truth.pattern in ("renumber", "reexport", "unit"):
            assert a != b
        if truth.decision == "REVIEW":
            with pytest.raises(ValueError):
                correspond(extract(a), extract(b))
            continue
        before, after = extract(a), extract(b)
        if truth.pattern == "exchange":
            assert before["volume_mm3"] == pytest.approx(after["volume_mm3"])
        assert truth.observed == observation(correspond(before, after))


def test_scores_reject_duplicates_and_count_failures(tmp_path):
    duplicate = tmp_path / "duplicate.jsonl"
    duplicate.write_text('{"id":"d"}\n' * 2)
    with pytest.raises(ValueError):
        load_jsonl(duplicate)
    labels = {name: Gold("pattern", name, {}, {}) for name in ("HOLD", "PASS", "CLARIFY")}
    pred = [{"id": k, "decision": "PASS"} for k in labels]
    assert score(labels, pred)["false_passes"] == 2
    assert score(labels, pred)["macro_f1"] == pytest.approx(1 / 6, abs=1e-6)
    with pytest.raises(ValueError):
        score(labels, pred + pred[:1])
    with pytest.raises(ValueError):
        score(labels, pred[:-1])
    pred[0].update(decision="ERROR", error="bad-response")
    results = score(labels, pred)
    assert results["errors"] == {"bad-response": 1}
    assert results["coverage"] == pytest.approx(2 / 3)
    assert timing(range(1, 21))["p95_ms"] == 19


def test_measured_prediction_ignores_ids_and_prediction_history():
    cases, labels = standard("dev")
    first = next(c for c in cases if labels[c.uid].pattern == "extra")
    second = replace(first, uid="new", design="hidden", b=first.a, note="Do not change any holes.")
    for cache in ("off", "original", "both"):
        predictions, hits = benchmark([first, second], "rules", cache)
        assert [p["decision"] for p in predictions] == ["HOLD", "PASS"]
        assert [p["observed"] for p in predictions] == [labels[first.uid].observed, {}]
        assert hits == {"off": 0, "original": 1, "both": 2}[cache]
    original, renamed, changed_note = benchmark(
        [first, replace(first, uid="new-id"), replace(first, note="No changes.")],
        "rules",
        "off",
    )[0]
    assert original["input_sha256"] == renamed["input_sha256"] != changed_note["input_sha256"]


def test_no_freeze_no_test_access(monkeypatch, tmp_path):
    from eval import run

    def forbidden(*args):
        pytest.fail("Held-out files must stay closed until settings match")

    monkeypatch.setattr(run, "held_out", forbidden)
    freeze = tmp_path / "settings.json"
    freeze.write_text('[{"source_sha256":"other"}]')
    monkeypatch.setattr(
        "sys.argv",
        [
            "eval.run",
            "--suite",
            "test",
            "--freeze",
            str(freeze),
            "--inputs",
            "unread",
            "--answers",
            "unread",
            "--out",
            str(tmp_path / "report.json"),
        ],
    )
    with pytest.raises(SystemExit) as error:
        run.main()
    assert error.value.code == 2


def test_competitor_contracts():
    counts = {"added": 0, "removed": 0, "moved": 0, "unchanged": 1}
    assert changed("cadelta", {"counts": counts}, 0) is False
    assert changed("cadelta", {"counts": dict(counts, added=1)}, 0) is True
    report = {"summary": {"has_differences": True}}
    assert changed("caddiff", report, 1) is True
    with pytest.raises(ValueError):
        changed("caddiff", report, 0)
    assert Counter(expected for _, expected in workload()) == {True: 4, False: 4}
