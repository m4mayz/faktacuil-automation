"""Pengecualian panjang naskah yang disetujui untuk satu run."""
import pytest
from pydantic import ValidationError

from faktacuil.models import Script
from faktacuil.steps.script import check_script, narration_word_range
from tests.faktacuil_fixtures import faktacuil_script


def _data(**extra) -> dict:
    return {**faktacuil_script().model_dump(), **extra}


def test_approved_word_count_survives_json_and_sets_exact_budget():
    script = Script.model_validate(_data(approved_word_count=131))
    restored = Script.model_validate_json(script.model_dump_json())
    assert narration_word_range(restored, 1.0) == (131, 131, 131)


def test_default_budget_stays_unchanged():
    assert narration_word_range(faktacuil_script(), 1.0) == (57, 46, 68)


def test_invalid_approved_counts_are_rejected():
    for count in [0, -1, 501, True, 131.5, '131']:
        with pytest.raises(ValidationError):
            Script.model_validate(_data(approved_word_count=count))


def test_approval_does_not_disable_other_script_checks():
    data = _data(approved_word_count=69)
    data['beats'][0]['queries'] = []
    issues, _ = check_script(Script.model_validate(data), '', video_speed=1.0)
    assert not any('The narration has' in issue for issue in issues)
    assert any('no search queries' in issue for issue in issues)
