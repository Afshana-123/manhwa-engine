"""Create original geometric comic fixtures with attributed speech."""
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.core.config import ROOT

LINES = [
    ("NARRATOR", "Before sunrise, three friends reached the river."),
    ("MIRA", "The bridge is broken. We must find another way."),
    ("JON", "The old ferry is still tied beside the tower."),
    ("ELI", "Wait. The water is rising around the steps."),
    ("NARRATOR", "Mira pointed toward the rope beside the ferry."),
    ("MIRA", "Jon, hold this rope while I bring Eli aboard."),
    ("JON", "I have it. Keep your feet away from the edge."),
    ("ELI", "I am afraid, but I will follow your voice."),
    ("NARRATOR", "The three friends climbed into the wooden boat."),
    ("MIRA", "Stay together. We can pull ourselves across."),
    ("JON", "The rope is caught. I cannot move it."),
    ("ELI", "There is a knot beneath your hand. Loosen it."),
    ("NARRATOR", "Jon loosened the knot and the ferry moved."),
    ("JON", "You saw it, Eli. You helped us reach the shore."),
    ("ELI", "I was still afraid. I just kept looking."),
    ("NARRATOR", "At sunrise, the friends stepped onto dry land."),
]


def main():
    destination = ROOT / "reports/phase_10_fixture"
    destination.mkdir(exist_ok=True)
    font = ImageFont.truetype(str(Path(os.environ["WINDIR"]) / "Fonts/arial.ttf"), 28)
    for page in range(8):
        size = (1400, 1000) if page % 2 else (1200, 1600)
        image = Image.new("RGB", size, "white")
        draw = ImageDraw.Draw(image)
        panel_height = size[1] // 2 - 30
        for panel in range(2):
            top = 20 + panel * (size[1] // 2)
            draw.rectangle((20, top, size[0] - 20, top + panel_height), outline="black", width=6)
            speaker, text = LINES[page * 2 + panel]
            draw.text((45, top + 30), speaker + ":", font=font, fill="black")
            draw.text((45, top + 80), text, font=font, fill="black")
            draw.rectangle((60, top + 180, size[0] - 60, top + panel_height - 30), fill=(120, 165, 200))
            for index, color in enumerate(("darkred", "darkblue", "darkgreen")):
                x = 200 + index * 250
                draw.ellipse((x, top + 210, x + 60, top + 270), fill=color)
                draw.line((x + 30, top + 270, x + 30, top + 350), fill=color, width=12)
        target = destination / f"page{page + 1}.png"
        if not target.exists():
            image.save(target)
    print(destination)


if __name__ == "__main__":
    main()
