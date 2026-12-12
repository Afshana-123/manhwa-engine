import json

import pytest

from app.engines.story import analyze


def fixture():
    return {"text": [
        {"text": "MIRA: The bridge is broken.", "text_id": "t1", "source_page": 1,
         "panel_ids": ["p1"], "confidence": 0.99, "polygon": [[1, 2], [8, 2], [8, 5], [1, 5]]},
        {"text": "A distant sound", "text_id": "t2", "source_page": 1,
         "panel_ids": ["p1"], "confidence": 0.8, "bbox": [10, 12, 20, 18]},
    ]}


class StoryFixture:
    def generate(self, prompt):
        source = json.loads(prompt.split("Input: ", 1)[1])
        classes, events = [], []
        for item in source:
            name = "MIRA" if item["text_id"] == "t1" else None
            classes.append({"text_id": item["text_id"],
                            "text_type": "character_dialogue" if name else "unknown",
                            "speaker_name": name,
                            "speaker_evidence": "explicit_label" if name else None})
            events.append({"source_text_ids": [item["text_id"]], "action": None,
                           "discovery": None, "conflict": None, "emotional_change": None,
                           "scene_transition": None, "continuity_note": None,
                           "uncertainty": None if name else "Role uncertain"})
        return json.dumps({"classifications": classes, "events": events})


def test_classification_and_source_metadata_are_preserved(tmp_path):
    result = analyze(fixture(), tmp_path, StoryFixture())
    assert len(result["events"]) == 2
    assert result["events"][0]["speaker_id"] == "character_mira"
    assert result["events"][1]["kind"] == "unknown"
    assert result["events"][0]["polygons"] == [fixture()["text"][0]["polygon"]]
    assert result["events"][1]["bounds"] == [[10, 12, 20, 18]]
    assert result["events"][1]["ocr_confidences"] == [0.8]
    assert result["uncertainties"]
    assert len(result["classifications"]) == 2


def test_provider_must_preserve_all_regions_in_reading_order(tmp_path):
    class Omitting(StoryFixture):
        def generate(self, prompt):
            result = json.loads(super().generate(prompt))
            result["events"].pop()
            return json.dumps(result)

    with pytest.raises(ValueError, match="every OCR region"):
        analyze(fixture(), tmp_path, Omitting())


def test_provider_cannot_invent_character_identity(tmp_path):
    class Inventing(StoryFixture):
        def generate(self, prompt):
            result = json.loads(super().generate(prompt))
            result["classifications"][1]["speaker_name"] = "KAI"
            result["classifications"][1]["speaker_evidence"] = "visual_guess"
            return json.dumps(result)

    with pytest.raises(ValueError, match="lacks explicit source evidence"):
        analyze(fixture(), tmp_path, Inventing())


def test_fallback_keeps_uncertain_text(tmp_path):
    result = analyze(fixture(), tmp_path)
    assert len(result["events"]) == 2
    assert result["events"][1]["kind"] == "unknown"
    assert result["events"][1]["speaker_id"] == "UNKNOWN"
