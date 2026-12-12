"""Classify comic text while retaining OCR evidence and ordered story events."""
import json
import re
from pathlib import Path

from app.engines.source.importer import write_json

TEXT_TYPES = {
    "character_dialogue", "internal_thought", "narration", "sound_effect",
    "environmental_text", "unknown",
}


def _order(region: dict) -> tuple:
    if region.get("reading_order_index") is not None:
        return region.get("source_page", 0), region["reading_order_index"]
    bounds = region.get("bounds") or region.get("bbox")
    polygon = region.get("polygon")
    if bounds:
        x, y = bounds[0], bounds[1]
    elif polygon:
        x, y = min(point[0] for point in polygon), min(point[1] for point in polygon)
    else:
        x = y = 0
    return region.get("source_page", 0), y, x, region.get("text_id", "")


def _fallback_classification(region: dict) -> dict:
    """Conservative rules for provider-free inspection; ambiguous OCR stays unknown."""
    text = region["text"].strip()
    label = re.match(r"^([A-Z][A-Z0-9 _'-]{0,30}):\s*(.+)$", text)
    if label:
        if label.group(1).strip().casefold() == "narrator":
            return {"text_id": region["text_id"], "text_type": "narration",
                    "speaker_name": None, "speaker_evidence": None,
                    "confidence": min(float(region.get("confidence", 0)), 0.99)}
        return {"text_id": region["text_id"], "text_type": "character_dialogue",
                "speaker_name": label.group(1).strip(), "speaker_evidence": "explicit_label",
                "confidence": min(float(region.get("confidence", 0)), 0.99)}
    if re.fullmatch(r"[!?.,…~\-—]+", text) or (text.isupper() and len(text) <= 30
                                                  and re.search(r"[!?~]", text)):
        kind = "sound_effect"
    elif text.startswith(("(", "[")) and text.endswith((")", "]")):
        kind = "internal_thought"
    elif re.search(r"\b(chapter|meanwhile|later|years? ago|to be continued)\b", text, re.I):
        kind = "narration"
    else:
        kind = "unknown"
    return {"text_id": region["text_id"], "text_type": kind, "speaker_name": None,
            "speaker_evidence": None, "confidence": 0.0 if kind == "unknown" else 0.45}


def _understand_chunk(chunk: list[dict], provider) -> tuple[list[dict], list[dict]]:
    prompt = (
        "Understand these ordered comic OCR records. Return JSON with classifications and events. "
        "For each input text_id, classify text_type as character_dialogue, internal_thought, narration, "
        "sound_effect, environmental_text, or unknown. Preserve ambiguity as unknown. Set speaker_name "
        "only when the text explicitly labels a speaker; otherwise use null and speaker_id UNKNOWN. "
        "Never infer identity from appearance or invent names. For events, preserve order and meaning; "
        "include source_text_ids, characters_involved (only explicit labels), action, discovery, conflict, "
        "emotional_change, scene_transition, continuity_note, and uncertainty. Do not add unsupported "
        "facts. Every source_text_id must occur exactly once across events. Input: "
        + json.dumps(chunk, ensure_ascii=False)
    )
    data = json.loads(provider.generate(prompt))
    classifications = data.get("classifications")
    events = data.get("events")
    ids = [region["text_id"] for region in chunk]
    if not isinstance(classifications, list) or not isinstance(events, list):
        raise ValueError("Story provider must return classifications and events arrays")
    by_id = {item.get("text_id"): item for item in classifications if isinstance(item, dict)}
    if set(by_id) != set(ids):
        raise ValueError("Story provider omitted or added OCR classifications")
    for item in by_id.values():
        if item.get("text_type") not in TEXT_TYPES:
            raise ValueError("Story provider returned an invalid text type")
        if item.get("speaker_name") and item.get("speaker_evidence") != "explicit_label":
            raise ValueError("Character identity lacks explicit source evidence")
    event_ids = [text_id for event in events for text_id in event.get("source_text_ids", [])]
    if event_ids != ids:
        raise ValueError("Story provider events must preserve every OCR region in reading order")
    return [by_id[text_id] for text_id in ids], events


def analyze(processed: dict, output: Path, provider=None) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    regions = sorted((dict(item) for item in processed["text"]), key=_order)
    classifications = []
    semantic_events = []
    if provider is None:
        classifications = [_fallback_classification(region) for region in regions]
        semantic_events = [{"source_text_ids": [region["text_id"]], "action": None,
                            "discovery": None, "conflict": None, "emotional_change": None,
                            "scene_transition": None, "continuity_note": None,
                            "uncertainty": "Local story model was not configured."}
                           for region in regions]
    else:
        for offset in range(0, len(regions), 12):
            classified, events = _understand_chunk(regions[offset:offset + 12], provider)
            classifications.extend(classified)
            semantic_events.extend(events)

    class_by_id = {item["text_id"]: item for item in classifications}
    region_by_id = {item["text_id"]: item for item in regions}
    characters = {}
    for region in regions:
        item = class_by_id[region["text_id"]]
        name = item.get("speaker_name")
        if not name:
            continue
        key = "character_" + re.sub(r"[^a-z0-9]", "_", name.lower()).strip("_")
        character = characters.setdefault(key, {
            "speaker_id": key, "name": name, "aliases": [], "description": None,
            "first_appearance": region.get("source_page"), "dialogue_references": [],
            "relationships": [], "identity_confidence": "explicit_text_label",
            "visual_reference": None,
        })
        character["dialogue_references"].append(region["text_id"])

    events = []
    uncertainties = []
    for index, semantic in enumerate(semantic_events, 1):
        source_ids = semantic["source_text_ids"]
        source_regions = [region_by_id[text_id] for text_id in source_ids]
        source_classes = [class_by_id[text_id] for text_id in source_ids]
        original_text = " ".join(item["text"].strip() for item in source_regions)
        text_type = source_classes[0]["text_type"] if len(source_classes) == 1 else "unknown"
        name = source_classes[0].get("speaker_name") if len(source_classes) == 1 else None
        if name and name.casefold() == "narrator":
            name, text_type = None, "narration"
        speaker_id = ("character_" + re.sub(r"[^a-z0-9]", "_", name.lower()).strip("_")) if name else "UNKNOWN"
        panel_ids = list(dict.fromkeys(panel for item in source_regions for panel in item.get("panel_ids", [])))
        page_ids = list(dict.fromkeys(item.get("source_page") for item in source_regions))
        event = {
            "event_id": f"event_{index:04}", "text": original_text,
            "original_text": original_text, "kind": text_type, "speaker_id": speaker_id,
            "characters_involved": [speaker_id] if speaker_id != "UNKNOWN" else [],
            "source_pages": page_ids, "source_text_ids": source_ids, "panel_ids": panel_ids,
            "bounds": [item.get("bounds", item.get("bbox")) for item in source_regions],
            "polygons": [item.get("polygon") for item in source_regions],
            "ocr_confidences": [item.get("confidence") for item in source_regions],
            "confidence": min((float(item.get("confidence", 0)) for item in source_regions), default=0),
            "action": semantic.get("action"), "discovery": semantic.get("discovery"),
            "conflict": semantic.get("conflict"), "emotional_change": semantic.get("emotional_change"),
            "scene_transition": semantic.get("scene_transition"),
            "continuity_note": semantic.get("continuity_note"),
            "uncertainty": semantic.get("uncertainty"),
        }
        events.append(event)
        if text_type == "unknown" or speaker_id == "UNKNOWN" or event["uncertainty"]:
            uncertainties.append({"event_id": event["event_id"], "source_text_ids": source_ids,
                                  "reason": event["uncertainty"] or "Text role or speaker is uncertain."})

    # A scene break requires positive model evidence; page changes alone remain traceable transitions.
    scenes = []
    for index, event in enumerate(events, 1):
        scenes.append({"scene_id": f"scene_{index:04}", "event_ids": [event["event_id"]],
                       "source_pages": event["source_pages"], "panel_ids": event["panel_ids"],
                       "scene_transition": event["scene_transition"]})
    result = {
        "events": events, "characters": list(characters.values()), "scenes": scenes,
        "summaries": [], "uncertainties": uncertainties, "classifications": classifications,
        "source_text_count": len(regions), "reading_order": [r["text_id"] for r in regions],
        "source_pages": sorted({r.get("source_page") for r in regions if r.get("source_page") is not None}),
    }
    for name, content in (
        ("story_summary", {"ordered_events": events, "extractive_events": events}),
        ("characters", result["characters"]), ("events", events), ("scenes", scenes),
        ("story_context", result), ("uncertainty_report", uncertainties),
        ("text_classifications", classifications),
    ):
        write_json(output / f"{name}.json", content)
    return result
