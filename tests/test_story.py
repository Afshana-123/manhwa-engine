import pytest

from app.engines.story import analyze


def fixture():
    return {"text": [
        {"text": "MIRA: The bridge is broken.", "text_id": "t1", "source_page": 1,
         "panel_ids": ["p1"], "confidence": 0.99},
        {"text": "A distant sound", "text_id": "t2", "source_page": 1,
         "panel_ids": ["p1"], "confidence": 0.8},
    ]}


def test_attribution_preserves_all_text(tmp_path):
    result = analyze(fixture(), tmp_path)
    assert len(result["events"]) == 2
    assert result["events"][0]["speaker_id"] == "character_mira"
    assert result["events"][1]["kind"] == "unresolved_text"
    assert result["uncertainties"]


def test_rejects_unknown_evidence(tmp_path):
    class Provider:
        def generate(self, prompt):
            return '{"summary":"unsupported","supporting_event_ids":["unknown"]}'

    with pytest.raises(ValueError, match="unsupported references"):
        analyze(fixture(), tmp_path, Provider())
