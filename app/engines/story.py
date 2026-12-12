"""Source-grounded episode context and explicitly attributed dialogue."""
import json
import re
from pathlib import Path

from app.engines.source.importer import write_json


def analyze(processed: dict, output: Path, provider=None) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    characters = {}
    events = []
    uncertainties = []
    regions = []
    index = 0
    while index < len(processed["text"]):
        region = dict(processed["text"][index])
        region["source_text_ids"] = [region["text_id"]]
        if re.fullmatch(r"[A-Z][A-Z ]{1,30}:", region["text"].strip()) and index + 1 < len(processed["text"]):
            following = processed["text"][index + 1]
            if following["source_page"] == region["source_page"] and following["panel_ids"] == region["panel_ids"]:
                region["text"] += " " + following["text"]
                region["source_text_ids"].append(following["text_id"])
                region["confidence"] = min(region["confidence"], following["confidence"])
                index += 1
        regions.append(region)
        index += 1
    for region in regions:
        original = region["text"]
        match = re.match(r"^([A-Z][A-Z ]{1,30}):\s*(.+)", original)
        speaker = "narrator"
        kind = "unresolved_text"
        content = original
        if match:
            name, content = match.groups()
            speaker = "character_" + re.sub(r"[^a-z0-9]", "_", name.lower())
            kind = "original_dialogue"
            characters.setdefault(speaker, {
                "speaker_id": speaker, "name": name, "aliases": [],
                "description": "Name explicitly present in OCR text",
                "first_appearance": region["source_page"], "dialogue_references": [],
                "relationships": [], "identity_confidence": "text_label_only",
            })["dialogue_references"].append(region["text_id"])
            if name == "NARRATOR":
                characters.pop(speaker, None)
                speaker = "narrator"
                kind = "original_narration"
        else:
            uncertainties.append({"text_id": region["text_id"], "reason": "Speaker and text role unresolved"})
        events.append({
            "event_id": f"event_{len(events) + 1:04}", "text": content,
            "original_text": original, "kind": kind, "speaker_id": speaker,
            "source_pages": [region["source_page"]], "source_text_ids": region["source_text_ids"],
            "panel_ids": region["panel_ids"], "confidence": region["confidence"],
        })
    summaries = []
    if provider:
        for offset in range(0, len(events), 12):
            chunk = events[offset:offset + 12]
            prompt = (
                "Summarize only the supplied source text. Do not infer unseen actions or "
                "identities. Return JSON with summary string and supporting_event_ids array. "
                "Mention uncertainty. Source records: " + json.dumps(chunk)
            )
            result = json.loads(provider.generate(prompt))
            allowed = {event["event_id"] for event in chunk}
            if not set(result.get("supporting_event_ids", [])).issubset(allowed):
                raise ValueError("Story provider returned unsupported references")
            summaries.append({**result, "review_required": True})
    scenes = [{
        "scene_id": f"scene_{index:04}", "event_ids": [event["event_id"]],
        "source_pages": event["source_pages"], "panel_ids": event["panel_ids"],
    } for index, event in enumerate(events, 1)]
    result = {
        "events": events, "characters": list(characters.values()), "scenes": scenes,
        "summaries": summaries, "uncertainties": uncertainties,
        "source_text_count": len(processed["text"]),
    }
    for name, content in (
        ("story_summary", {"chunks": summaries, "extractive_events": events}),
        ("characters", result["characters"]), ("events", events), ("scenes", scenes),
        ("story_context", result), ("uncertainty_report", uncertainties),
    ):
        write_json(output / f"{name}.json", content)
    return result
