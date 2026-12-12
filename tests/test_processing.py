from pathlib import Path

from PIL import Image, ImageDraw

from app.engines.processing import panel_boxes


def test_panels_and_full_page_fallback():
    image = Image.new("RGB", (600, 900), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((20, 20, 580, 420), outline="black", width=5)
    draw.rectangle((20, 460, 580, 880), outline="black", width=5)
    boxes, review = panel_boxes(image)
    assert len(boxes) == 2 and not review
    assert boxes[0][1] < boxes[1][1]
    full, review = panel_boxes(Image.new("RGB", (900, 600), "gray"))
    assert full == [[0, 0, 900, 600]] and review


def test_real_cpu_ocr(tmp_path):
    import os

    from PIL import ImageFont

    from app.engines.processing import RapidOCRProvider

    image = Image.new("RGB", (900, 300), "white")
    font = ImageFont.truetype(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf"), 32)
    ImageDraw.Draw(image).text((30, 60), "The bridge is broken.", font=font, fill="black")
    source = tmp_path / "dialogue.png"
    image.save(source)
    regions = RapidOCRProvider().recognize(source)
    assert "bridge is broken" in " ".join(r["text"] for r in regions)
    assert all(0 <= r["confidence"] <= 1 for r in regions)
