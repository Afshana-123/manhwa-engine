from PIL import Image

from app.engines.slideshow import compose
from app.engines.subtitles import stamp, subtitles


def test_composition_and_subtitles(tmp_path):
    source = tmp_path / "source.png"
    Image.new("RGB", (600, 900), "red").save(source)
    target = tmp_path / "scene.png"
    compose(source, target)
    with Image.open(target) as image:
        assert image.size == (1920, 1080)
        assert image.getpixel((960, 540)) == (255, 0, 0)
        assert image.getpixel((0, 0))[0] < 255
    result = subtitles([{"start": 0, "end": 2.5, "text": "Hello."}], tmp_path)
    assert result["segments"] == 1
    assert "00:00:02,500" in (tmp_path / "subtitles.srt").read_text()
    assert stamp(3599.9999) == "01:00:00,000"
