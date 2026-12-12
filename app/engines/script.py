"""Adapt ordered story events into source-grounded single-narrator recap speech."""
import json
import re
from pathlib import Path

from app.engines.source.importer import write_json

DELIVERY = {
    "neutral": (1.0, 0.25), "suspenseful": (0.94, 0.4),
    "sad": (0.94, 0.4), "excited": (1.04, 0.2), "serious": (0.97, 0.3),
}
PERSONAL_PRONOUNS = re.compile(r"\b(I|me|my|mine|we|us|our|ours|you|your|yours)\b", re.I)


def _normalize(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def adapt_dialogue(event: dict, name: str, provider, story_context: dict | None = None) -> tuple[str, str]:
    if provider is None:
        raise ValueError("Comic narration adaptation requires a configured local narration provider")
    context_events = (story_context or {}).get("events", [])
    prompt = (
        "Adapt this comic event into concise, natural third-person recap narration for one narrator. "
        "Use the ordered story context to resolve references, while preserving event order, meaning, "
        "negations, uncertainty, and emotional change. Do not add actions, motives, relationships, "
        "identities, or scene facts absent from the source records. Never quote the OCR verbatim, and "
        "do not use first- or second-person pronouns. If interpretation is uncertain, state that "
        "uncertainty plainly instead of filling gaps. Keep sound effects concise and describe their "
        "audible implication only when supported. Return JSON with narration and emotion, where emotion "
        "is one of neutral, suspenseful, sad, excited, serious. Structured source: "
        + json.dumps({
            "character": name, "dialogue": event["text"], "event": event,
            "story_context": context_events,
        }, ensure_ascii=False)
    )
    for attempt in range(3):
        if hasattr(provider, "narration_adapter_calls"):
            provider.narration_adapter_calls += 1
        response = json.loads(provider.generate(prompt))
        text = response.get("narration", "").strip()
        emotion = response.get("emotion", "neutral")
        error = None
        if not text or emotion not in DELIVERY:
            error = "Narration provider returned an invalid adaptation"
        elif PERSONAL_PRONOUNS.search(text):
            error = "Adapted narration still contains first- or second-person speech"
        elif _normalize(text) == _normalize(event["text"]):
            error = "Adapted narration copied the raw OCR source"
        elif len(text.split()) < 3:
            error = "Adapted narration is too fragmentary to form a coherent recap sentence"
        if error is None:
            return text, emotion
        if attempt == 2:
            raise ValueError(error)
        prompt += (
            "\nThe previous response failed validation: " + error
            + ". Rewrite it as a complete indirect third-person sentence grounded only in the "
            "structured source. Previous response: " + json.dumps(response)
        )
    raise AssertionError("Unreachable adaptation state")


def validate_narration(story: dict, script: dict, expected_pages: list[int] | None = None) -> dict:
    """Hard gate before voice generation; uncertain source interpretations remain review flags."""
    errors = []
    segments = script.get("segments", [])
    events = story.get("events", [])
    if len(segments) != len(events):
        errors.append(f"Narration segment count {len(segments)} does not cover {len(events)} events")
    expected_ids = [event["event_id"] for event in events]
    actual_ids = [segment.get("source_event_id") for segment in segments]
    if actual_ids != expected_ids:
        errors.append("Narration source events are missing, duplicated, or out of reading order")
    expected_text_ids = [text_id for event in events for text_id in event.get("source_text_ids", [])]
    actual_text_ids = [text_id for segment in segments for text_id in segment.get("source_text_ids", [])]
    if actual_text_ids != expected_text_ids:
        errors.append("Narration source text trace is incomplete, duplicated, or out of order")
    seen = set()
    pages = []
    for segment in segments:
        text = segment.get("text", "").strip()
        if not text or len(text.split()) < 3:
            errors.append(f"Narration is incoherent or incomplete for {segment.get('source_event_id')}")
        if PERSONAL_PRONOUNS.search(text):
            errors.append(f"First- or second-person phrasing in {segment.get('source_event_id')}")
        source = segment.get("source_text", "")
        if _normalize(text) == _normalize(source):
            errors.append(f"Raw OCR was copied into narration for {segment.get('source_event_id')}")
        normalized = _normalize(text)
        if normalized in seen:
            errors.append(f"Duplicate narration: {segment.get('source_event_id')}")
        seen.add(normalized)
        pages.extend(segment.get("source_pages", []))
    ordered_pages = list(dict.fromkeys(pages))
    if ordered_pages != sorted(ordered_pages):
        errors.append("Narration source pages are not in reading order")
    if expected_pages is not None and ordered_pages != expected_pages:
        errors.append(f"Narration pages {ordered_pages} do not match imported pages {expected_pages}")
    report = {
        "passed": not errors, "errors": errors,
        "review_required": bool(story.get("uncertainties")),
        "uncertainties": story.get("uncertainties", []),
        "source_events": len(events), "narration_segments": len(segments),
        "source_text_ids": len(expected_text_ids), "narrated_text_ids": len(actual_text_ids),
        "source_pages": ordered_pages,
    }
    if errors:
        raise ValueError("Narration validation failed: " + "; ".join(errors))
    return report


def build_script(
    story: dict, output: Path, narrator_voice: str = "bm_fable",
    tts_provider: str = "kokoro", narration_provider=None, reviewed_narration=None,
) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    if tts_provider == "windows" and narrator_voice == "bm_fable":
        narrator_voice = "Microsoft David Desktop"
    narrator = {
        "speaker_id": "narrator", "display_name": "Narrator", "provider": tts_provider,
        "voice_id": narrator_voice, "language": "en-gb" if narrator_voice.startswith("b") else "en-us",
        "speed": 0.95, "delivery": "storytelling", "pitch": None,
    }
    names = {character["speaker_id"]: character["name"].title() for character in story["characters"]}
    segments = []
    reviewed_narration = reviewed_narration or {}
    if set(reviewed_narration) - {event["event_id"] for event in story["events"]}:
        raise ValueError("Reviewed narration refers to unknown source events")
    if story["events"] and narration_provider is None and not reviewed_narration:
        raise ValueError("Every comic event requires the automatic narration adapter or a reviewed edit")
    adapter_start = getattr(narration_provider, "narration_adapter_calls", 0)
    excluded = []
    for scene, event in zip(story["scenes"], story["events"], strict=True):
        text, emotion = "", "neutral"
        kind = "adapted_narration"
        reviewed = reviewed_narration.get(event["event_id"])
        if reviewed is not None:
            if reviewed.get("source_text") != event["text"] or not reviewed.get("reason"):
                raise ValueError("Reviewed narration must match its source and explain the edit")
            if reviewed.get("exclude_label"):
                raise ValueError("Comic source events cannot be silently excluded")
            text, emotion = reviewed.get("narration", "").strip(), reviewed.get("emotion", "neutral")
            if not text or emotion not in DELIVERY or PERSONAL_PRONOUNS.search(text):
                raise ValueError("Invalid reviewed third-person narration")
            kind = "reviewed_narration"
        else:
            text, emotion = adapt_dialogue(
                event, names.get(event["speaker_id"], "An unidentified character"),
                narration_provider, story,
            )
        speed, pause = DELIVERY[emotion]
        segments.append({
            "segment_id": f"seg_{len(segments) + 1:04}", "source_event_id": event["event_id"],
            "scene_id": scene["scene_id"], "speaker_id": "narrator", "text": text,
            "source_text": event["text"], "source_character_id": event["speaker_id"],
            "source_text_type": event["kind"], "kind": kind, "emotion": emotion,
            "delivery": "storytelling", "speed_multiplier": speed, "pause_seconds": pause,
            "estimated_duration": len(text.split()) / 2.5,
            "source_pages": event["source_pages"], "source_text_ids": event["source_text_ids"],
            "panel_ids": event["panel_ids"], "voice_provider": tts_provider,
            "voice_id": narrator_voice,
        })
    adapter_call_count = (
        getattr(narration_provider, "narration_adapter_calls") - adapter_start
        if narration_provider is not None and hasattr(narration_provider, "narration_adapter_calls")
        else sum(segment["kind"] == "adapted_narration" for segment in segments)
    )
    quality = {
        "source_events": len(story["events"]), "segments": len(segments),
        "omitted_dialogue": 0, "mode": "single_narrator", "editorial_review_required": True,
        "excluded_labels": excluded, "reviewed_event_ids": list(reviewed_narration),
        "adapter_invocations": adapter_call_count,
        "limitations": ["Uncertain interpretations require source review."],
    }
    script = {"schema_version": "3.0", "segments": segments, "narrator": narrator, "quality": quality}
    validation = validate_narration(story, script, story.get("source_pages"))
    script["validation"] = validation
    write_json(output / "final_script.json", script)
    write_json(output / "narrator_settings.json", narrator)
    write_json(output / "script_quality_report.json", quality)
    write_json(output / "narration_validation.json", validation)
    (output / "final_script.txt").write_text(
        "\n\n".join(segment["text"] for segment in segments), encoding="utf-8"
    )
    return script
