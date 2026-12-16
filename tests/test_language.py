"""Independent positive instructions and minimal contrast cases."""

import pytest

from api.predict import parse

INVENTORY = [dict(id="H17", x_mm=-21, y_mm=13, diameter_mm=7.5)]


@pytest.mark.parametrize(
    "text",
    [
        "Please adjust hole H17 to a finished diameter of 9 millimetres.",
        "Fit Ø9 mm at the rear left bore, leave everything else as is.",
        "Change the H17 diameter 7.5 mm → 9 mm.",
        "The rear left-hand hole shall be enlarged to 9 mm.",
        "H17 should measure 9 mm in diameter.",
        "New diameter of H17: Ø9 mm.",
        "Kindly open H17 to 9 mm. No other changes needed.",
        "Change the rear left hole (H17) to a finished diameter of 9 mm for this revision.",
        "Could you please set H17 to 9 mm?",
    ],
)
def test_preserves_verbatim_evidence(text):
    intent = parse(text, INVENTORY)
    assert intent["status"] == "edit"
    (edit,) = intent["edits"]
    assert edit["id"] == "H17" and edit["target_mm"] == 9
    assert edit["quote"] in text


@pytest.mark.parametrize(
    "text",
    [
        "Do not adjust hole H17 to 9 mm.",
        "H17 should measure 9 mm, subject to review.",
        "The rear left-hand hole shall be reduced to 9 mm.",
        "H17 should measure 9 mm in depth.",
        "New diameter of H17: 9 or 11 mm.",
        "Use 9 mm instead of 8 mm for H17.",
        "Keep the bore unchanged.",
        "Kindly open H17 to 9 mm and leave all holes as is.",
        "Set the front right hole (H17) to 9 mm.",
        "Should we set H17 to 9 mm?",
        "Drill out H17 to 6 mm.",
    ],
)
def test_rejects_incomplete_or_conflicting_authority(text):
    assert parse(text, INVENTORY)["status"] == "ambiguous"


def test_whole_design_intent():
    for instruction in (
        "Make no dimensional changes.",
        "Keep all bores intact.",
        "Preserve existing hole sizes.",
    ):
        assert parse(instruction, INVENTORY)["status"] == "unchanged"
