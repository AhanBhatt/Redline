"""Check archived studies without calling a model or making new predictions."""

import json
import shutil
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

import pytest

from api.geometry import make_step
from eval.score import score
from eval.suites import held_out
from scripts.fresh_study import assemble

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("folder", ["", "followup", "independent", "release-study"])
def test_declared_comparison_uses_matched_measurements(folder):
    path = REPORTS / folder
    settings = read(path / "freeze.json")
    assert {row["mode"] for row in settings} == {"direct", "regex", "rules", "hybrid", "ollama"}
    trials = [read(path / f"test-{row['mode']}.json") for row in settings]
    assert [trial["settings"] for trial in trials] == settings
    reference = None
    for trial in trials:
        data = trial["predictions"]
        assert len({r["id"] for r in data}) == len(data) == trial["summary"]["n"] == 48
        rows = [(r["id"], r["input_sha256"], r["observed"]) for r in data]
        if reference is None:
            reference = rows
        assert reference == rows
        digest = sha256(b"".join(bytes.fromhex(r[1]) for r in rows))
        assert digest.hexdigest() == trial["summary"]["inputs_sha256"]


@pytest.mark.parametrize("folder", ["followup", "independent"])
def test_regenerate_synthetic_inputs_and_rescore_archives(folder, tmp_path):
    directory = REPORTS / folder
    program = tmp_path / "generate.py"
    shutil.copyfile(directory / program.name, program)
    subprocess.run([sys.executable, str(program)], cwd=tmp_path, check=True)
    declaration = (ROOT / "docs/study.md").read_text(encoding="utf-8")
    inputs = tmp_path / "inputs.jsonl"
    keys = tmp_path / "answers.jsonl"
    for file in (program, inputs, keys):
        assert sha256(file.read_bytes()).hexdigest() in declaration
    assert_regenerated_scores(directory, inputs, keys)


def test_rescore_release_study(tmp_path):
    directory = REPORTS / "release-study"
    for note in directory.glob("notes-*.json"):
        shutil.copyfile(note, tmp_path / note.name)
    assemble(tmp_path)
    inputs, keys = tmp_path / "inputs.jsonl", tmp_path / "answers.jsonl"
    declaration = (ROOT / "docs/study.md").read_text(encoding="utf-8")
    for file in (inputs, keys):
        assert sha256(file.read_bytes()).hexdigest() in declaration
    assert_regenerated_scores(directory, inputs, keys)


def assert_regenerated_scores(directory, inputs, keys):
    samples, labels = held_out(inputs, keys)
    expected = []
    for case in samples:
        digest = sha256()
        for field in (*case.export(make_step), case.note.encode("utf-8")):
            digest.update(len(field).to_bytes(8, "big"))
            digest.update(field)
        expected.append((case.uid, digest.hexdigest()))
    for report in directory.glob("test-*.json"):
        archive = read(report)
        predictions = archive["predictions"]
        assert [(r["id"], r["input_sha256"]) for r in predictions] == expected
        for key, value in score(labels, predictions).items():
            assert archive["summary"][key] == value
