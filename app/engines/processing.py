"""CPU panel geometry and OCR with conservative full-page fallback."""
import json
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from app.engines.source.importer import write_json
from app.engines.source.safety import digest


class RapidOCRProvider:
    def __init__(self, threads: int = 2):
        from rapidocr_onnxruntime import RapidOCR
        self.engine = RapidOCR(intra_op_num_threads=threads, inter_op_num_threads=1)

    def recognize(self, image: Path) -> list[dict]:
        result, _ = self.engine(str(image))
        return [
            {"polygon": box, "text": text, "confidence": float(confidence)}
            for box, text, confidence in result or []
        ]


def panel_boxes(image: Image.Image, direction: str = "ltr") -> tuple[list[list[int]], bool]:
    gray = np.asarray(image.convert("L"))
    scale = min(1.0, 1600 / max(image.size))
    small = cv2.resize(gray, None, fx=scale, fy=scale)
    mask = cv2.threshold(small, 210, 255, cv2.THRESH_BINARY_INV)[1]
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    total = small.shape[0] * small.shape[1]
    for contour in contours:
        x, y, width, height = cv2.boundingRect(contour)
        if width * height >= total * 0.08 and min(width, height) >= 80:
            boxes.append([round(x / scale), round(y / scale),
                          round((x + width) / scale), round((y + height) / scale)])
    # Ambiguous overlaps and irregular layouts retain the original full page.
    confident = 2 <= len(boxes) <= 12
    if confident:
        confident = all(
            min(a[2], b[2]) <= max(a[0], b[0]) or min(a[3], b[3]) <= max(a[1], b[1])
            for i, a in enumerate(boxes) for b in boxes[i + 1:]
        )
    if not confident:
        return [[0, 0, image.width, image.height]], True
    boxes.sort(key=lambda box: (box[1] // max(1, image.height // 20),
                               -box[0] if direction == "rtl" else box[0]))
    return boxes, False


def process(workspace: Path, ocr=None, direction: str = "ltr", output: Path | None = None) -> dict:
    manifest = json.loads((workspace / "metadata/manifest.json").read_text(encoding="utf-8"))
    root = output or workspace / "processed"
    for name in ("pages", "panels", "ocr", "metadata"):
        (root / name).mkdir(parents=True, exist_ok=True)
    ocr = ocr or RapidOCRProvider()
    panels, text, order = [], [], []
    started = time.perf_counter()
    for page in manifest["pages"]:
        if page["validation_status"] != "valid" or page.get("is_duplicate"):
            continue
        source = workspace / page["extracted_path"]
        key = digest(source)
        with Image.open(source) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
        normalized = root / "pages" / f"{page['page_id']}.png"
        image.save(normalized)
        boxes, review = panel_boxes(image, direction)
        cache = root / "ocr" / f"{key}_rapidocr_v1.json"
        if cache.exists():
            regions = json.loads(cache.read_text(encoding="utf-8"))
        else:
            regions = ocr.recognize(normalized)
            regions.sort(key=lambda r: (min(p[1] for p in r["polygon"]),
                                       min(p[0] for p in r["polygon"])))
            write_json(cache, regions)
        page_panels = []
        for index, box in enumerate(boxes, 1):
            identifier = f"{page['page_id']}_panel_{index:03}"
            target = root / "panels" / f"{identifier}.png"
            image.crop(box).save(target)
            panel = {
                "panel_id": identifier, "source_page": page["page_index"],
                "source_path": page["extracted_path"], "bounds": box,
                "coordinate_space": "exif_normalized_page", "review_required": review,
                "confidence": 0.4 if review else 0.8,
                "image": target.relative_to(workspace).as_posix(),
            }
            panels.append(panel)
            page_panels.append(panel)
        for index, region in enumerate(regions, 1):
            center = np.asarray(region["polygon"]).mean(axis=0)
            matching_panels = [p for p in page_panels
                       if p["bounds"][0] <= center[0] <= p["bounds"][2]
                       and p["bounds"][1] <= center[1] <= p["bounds"][3]]
            matches = [p["panel_id"] for p in matching_panels]
            polygon = region["polygon"]
            xs, ys = [point[0] for point in polygon], [point[1] for point in polygon]
            text.append({
                **region, "text_id": f"{page['page_id']}_text_{index:03}",
                "source_page": page["page_index"], "panel_ids": matches,
                "panel_number": next((n for n, panel in enumerate(page_panels, 1)
                                       if panel["panel_id"] in matches), None),
                "bounds": [round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))],
                "kind": "unresolved", "review_required": len(matches) != 1 or region["confidence"] < 0.8,
            })
        order.append({"source_page": page["page_index"], "panels": [p["panel_id"] for p in page_panels],
                      "review_required": review, "direction": direction})
    text.sort(key=lambda region: (
        region["source_page"], region["panel_number"] or 0,
        min(point[1] for point in region["polygon"]),
        -min(point[0] for point in region["polygon"]) if direction == "rtl"
        else min(point[0] for point in region["polygon"]), region["text_id"],
    ))
    for index, region in enumerate(text, 1):
        region["reading_order_index"] = index
    report = {"pages": len(order), "panels": len(panels), "text_regions": len(text),
              "review_pages": sum(p["review_required"] for p in order),
              "duration_seconds": time.perf_counter() - started}
    for name, value in (("panel_manifest", panels), ("ocr_results", text),
                        ("reading_order", order), ("processing_report", report)):
        path = root / "metadata" / f"{name}.json"
        if path.exists():
            path.unlink()
        write_json(path, value)
    return {"panels": panels, "text": text, "order": order, "report": report}
