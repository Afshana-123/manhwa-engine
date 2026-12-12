import json

import pytest

from app.engines.script import adapt_dialogue, build_script
from app.engines.story import analyze


class NarrationFixture:
    calls = 0

    def generate(self, prompt):
        self.calls += 1
        source = json.loads(prompt.split("Structured source: ", 1)[1])
        text = {"The storm arrived.": "A storm swept into the scene.",
                "Take my hand.": "Mira urged the others to take their hand.",
                "Hold on.": "Jon urged everyone to hold on."}[source["dialogue"]]
        return json.dumps({"narration": text, "emotion": "serious"})


def story_fixture(tmp_path):
    regions = [
        {"text": text, "text_id": str(i), "source_page": 1, "panel_ids": ["p1"], "confidence": 1}
        for i, text in enumerate(["NARRATOR: The storm arrived.", "MIRA: Take my hand.", "JON: Hold on."])
    ]
    return analyze({"text": regions}, tmp_path / "story")


def test_single_narrator_and_all_dialogue(tmp_path):
    story = story_fixture(tmp_path)
    script = build_script(story, tmp_path / "script", narration_provider=NarrationFixture())
    assert len(script["segments"]) == 3
    assert {s["speaker_id"] for s in script["segments"]} == {"narrator"}
    assert "speakers" not in script
    assert script["segments"][1]["kind"] == "adapted_narration"
    assert script["segments"][1]["source_text"] == "Take my hand."
    assert script["segments"][1]["source_text_ids"]
    assert script["quality"]["omitted_dialogue"] == 0
    assert script["quality"]["adapter_invocations"] == 3
    assert all(segment["kind"] == "adapted_narration" for segment in script["segments"])
    assert not (tmp_path / "script/speaker_assignments.json").exists()


def test_voice_config_and_missing_adapter(tmp_path):
    story = story_fixture(tmp_path)
    with pytest.raises(ValueError, match="requires"):
        build_script(story, tmp_path / "missing")
    script = build_script(story, tmp_path / "script", "bm_george",
                          narration_provider=NarrationFixture())
    assert {segment["voice_id"] for segment in script["segments"]} == {"bm_george"}


def test_unknown_regions_cannot_bypass_the_adapter(tmp_path):
    story = story_fixture(tmp_path)
    class Refusing:
        calls = 0

        def generate(self, prompt):
            self.calls += 1
            source = json.loads(prompt.split("Structured source: ", 1)[1])
            return json.dumps({"narration": source["dialogue"], "emotion": "neutral"})

    provider = Refusing()
    with pytest.raises(ValueError, match="copied the raw OCR source"):
        build_script(story, tmp_path / "refused", narration_provider=provider)
    assert provider.calls >= 3


def test_rejects_direct_character_speech(tmp_path):
    class Invalid:
        def generate(self, prompt):
            return '{"narration":"I will hold on.","emotion":"neutral"}'

    with pytest.raises(ValueError, match="first- or second-person"):
        build_script(story_fixture(tmp_path), tmp_path / "script", narration_provider=Invalid())


def test_retries_invalid_adaptation_with_feedback():
    class Correcting:
        calls = 0

        def generate(self, prompt):
            self.calls += 1
            if self.calls == 1:
                return '{"narration":"Take my hand.","emotion":"neutral"}'
            assert "failed validation" in prompt
            return '{"narration":"Mira offered their hand.","emotion":"serious"}'

    provider = Correcting()
    assert adapt_dialogue({"text": "Take my hand."}, "Mira", provider) == (
        "Mira offered their hand.", "serious"
    )
    assert provider.calls == 2


def test_reviewed_narration_preserves_source_and_rejects_stale_edits(tmp_path):
    story = story_fixture(tmp_path)
    event = story["events"][1]
    reviewed = {event["event_id"]: {
        "source_text": event["text"], "narration": "Mira offered their hand.",
        "reason": "Checked against the source.",
    }}
    script = build_script(story, tmp_path / "reviewed", narration_provider=NarrationFixture(),
                          reviewed_narration=reviewed)
    assert script["segments"][1]["kind"] == "reviewed_narration"
    assert script["segments"][1]["source_text"] == "Take my hand."
    reviewed[event["event_id"]]["source_text"] = "Stale source"
    with pytest.raises(ValueError, match="match its source"):
        build_script(story, tmp_path / "stale", reviewed_narration=reviewed)


def test_reviewed_edit_cannot_exclude_dialogue(tmp_path):
    story = story_fixture(tmp_path)
    event = story["events"][1]
    reviewed = {event["event_id"]: {
        "source_text": event["text"], "exclude_label": True, "reason": "Invalid removal",
    }}
    with pytest.raises(ValueError, match="cannot be silently excluded"):
        build_script(story, tmp_path / "invalid", reviewed_narration=reviewed)
