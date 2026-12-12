"""Landscape artwork composition and an audio-derived scene timeline."""
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from app.engines.source.importer import write_json


def compose(source: Path, target: Path) -> None:
    with Image.open(source) as original:
        artwork = ImageOps.exif_transpose(original).convert("RGB")
    background = ImageOps.fit(artwork, (1920, 1080), method=Image.Resampling.LANCZOS)
    background = ImageEnhance.Brightness(background.filter(ImageFilter.GaussianBlur(35))).enhance(0.55)
    foreground = ImageOps.contain(artwork, (1760, 920), method=Image.Resampling.LANCZOS)
    background.paste(foreground, ((1920 - foreground.width) // 2, (1080 - foreground.height) // 2))
    target.parent.mkdir(parents=True, exist_ok=True)
    background.save(target)


def compose_timeline(workspace: Path, panels: list[dict], voice: dict, output: Path) -> list[dict]:
    output.mkdir(parents=True, exist_ok=True)
    by_id = {panel["panel_id"]: panel for panel in panels}
    timeline = []
    cursor = 0.0
    for asset in voice["assets"]:
        candidates = [by_id[key] for key in asset["panel_ids"] if key in by_id]
        if not candidates:
            candidates = [p for p in panels if p["source_page"] in asset["source_pages"]]
        if not candidates:
            raise ValueError("No source-related artwork for speech segment")
        panel = candidates[0]
        image = output / f"{asset['asset_id']}.png"
        compose(workspace / panel["image"], image)
        duration = asset["duration"]
        timeline.append({
            **asset, "image": str(image.resolve()), "panel_id": panel["panel_id"],
            "start": cursor, "end": cursor + duration, "duration": duration,
            "transition": "hard_cut", "motion": "static", "subtitle_text": asset["text"],
        })
        cursor += duration
    write_json(output / "scene_timeline.json", timeline)
    write_json(output / "slideshow_manifest.json", {"resolution": [1920, 1080], "scenes": timeline})
    write_json(output / "visual_render_report.json", {"scenes": len(timeline), "duration": cursor})
    return timeline
