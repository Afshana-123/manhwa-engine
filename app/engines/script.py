"""Assemble source-grounded, single-narrator recap speech."""
import json
import re
from pathlib import Path

from app.engines.source.importer import write_json

DELIVERY = {
    "neutral": (1.0, 0.25), "suspenseful": (0.94, 0.4),
    "sad": (0.94, 0.4), "excited": (1.04, 0.2), "serious": (0.97, 0.3),
}


def adapt_dialogue(event: dict, name: str, provider) -> tuple[str, str]:
    if provider is None:
        raise ValueError("Dialogue adaptation requires a configured local narration provider")
    prompt = (
        "Convert the supplied character dialogue into natural third-person recap narration. "
        "Preserve its meaning, negations, uncertainty and requests. Do not add facts, motives, "
        "relationships or an addressee unsupported by the source. Use the supplied character "
        "name and singular they when gender is unknown. Do not quote dialogue or use first/"
        "second-person speech. Return JSON with narration and emotion. Emotion must be one "
        "of neutral, suspenseful, sad, excited, serious. Source: "
        + json.dumps({"character": name, "dialogue": event["text"]})
    )
    for attempt in range(3):
        response = json.loads(provider.generate(prompt))
        text = response.get("narration", "").strip()
        emotion = response.get("emotion", "neutral")
        error = None
        if not text or emotion not in DELIVERY:
            error = "Narration provider returned an invalid adaptation"
        elif re.search(r"\b(I|me|my|mine|we|us|our|you|your)\b", text, re.IGNORECASE):
            error = "Adapted narration still contains first- or second-person speech"
        if error is None:
            return text, emotion
        if attempt == 2:
            raise ValueError(error)
        prompt += (
            "\nThe previous response failed validation: " + error
            + ". Rewrite it as indirect reported speech using character names or they/their. "
            "For example, 'Take my hand' becomes 'The character offered their hand.' "
            "Do not include any direct quotation. Previous response: " + json.dumps(response)
        )
    raise AssertionError("Unreachable adaptation state")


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
    names = {character["speaker_id"]: character["name"].title()
             for character in story["characters"]}
    segments = []
    reviewed_narration = reviewed_narration or {}
    if set(reviewed_narration) - {event["event_id"] for event in story["events"]}:
        raise ValueError("Reviewed narration refers to unknown source events")
    excluded = []
    for scene, event in zip(story["scenes"], story["events"], strict=True):
        text, emotion = event["text"], "neutral"
        kind = event["kind"]
        reviewed = reviewed_narration.get(event["event_id"])
        if reviewed is not None:
            if reviewed.get("source_text") != event["text"] or not reviewed.get("reason"):
                raise ValueError("Reviewed narration must match its source and explain the edit")
            if reviewed.get("exclude_label"):
                if kind != "unresolved_text" or len(event["text"].split()) > 2:
                    raise ValueError("Only reviewed unresolved labels may be excluded")
                excluded.append({"event_id": event["event_id"], **reviewed})
                continue
            text, emotion = reviewed.get("narration", "").strip(), reviewed.get("emotion", "neutral")
            if not text or emotion not in DELIVERY or re.search(
                r"\b(I|me|my|mine|we|us|our|you|your)\b", text, re.IGNORECASE
            ):
                raise ValueError("Invalid reviewed third-person narration")
            kind = "reviewed_narration"
        elif kind == "original_dialogue":
            text, emotion = adapt_dialogue(
                event, names.get(event["speaker_id"], "An unidentified character"), narration_provider
            )
            kind = "adapted_narration"
        speed, pause = DELIVERY[emotion]
        segments.append({
            "segment_id": f"seg_{len(segments) + 1:04}", "scene_id": scene["scene_id"],
            "speaker_id": "narrator", "text": text, "source_text": event["text"],
            "source_character_id": event["speaker_id"], "kind": kind,
            "emotion": emotion, "delivery": "storytelling",
            "speed_multiplier": speed, "pause_seconds": pause,
            "estimated_duration": len(text.split()) / 2.5,
            "source_pages": event["source_pages"], "source_text_ids": event["source_text_ids"],
            "panel_ids": event["panel_ids"], "voice_provider": tts_provider,
            "voice_id": narrator_voice,
        })
    quality = {
        "source_events": len(story["events"]), "segments": len(segments),
        "omitted_dialogue": 0, "mode": "single_narrator",
        "editorial_review_required": True, "excluded_labels": excluded,
        "reviewed_event_ids": list(reviewed_narration),
        "limitations": ["Meaning and delivery require source comparison and listening."],
    }
    script = {"schema_version": "2.0", "segments": segments, "narrator": narrator, "quality": quality}
    write_json(output / "final_script.json", script)
    write_json(output / "narrator_settings.json", narrator)
    write_json(output / "script_quality_report.json", quality)
    (output / "final_script.txt").write_text(
        "\n\n".join(segment["text"] for segment in segments), encoding="utf-8"
    )
    return script
