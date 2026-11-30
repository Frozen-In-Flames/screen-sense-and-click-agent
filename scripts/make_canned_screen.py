"""Build the canned screen image used by the demo and the recorded run.

Draws a simple desktop: a title bar and a column of menu labels, using
DejaVu Sans Bold so Tesseract reads it reliably. Writes the image to
``docs/canned_screen.png`` and prints the drawn label boxes as JSON.
"""

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
LABELS = ["Settings", "Files", "Music", "Photos"]
SIZE = (800, 400)


def make_screen(labels=None, size=SIZE):
    labels = labels or LABELS
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(FONT_PATH, 28)
    draw.rectangle([0, 0, size[0], 48], fill=(30, 60, 120))
    draw.text((16, 10), "My Desktop", fill="white", font=font)
    boxes = {}
    y = 80
    for label in labels:
        left, top, right, bottom = draw.textbbox((60, y), label, font=font)
        draw.text((60, y), label, fill="black", font=font)
        boxes[label] = {
            "x": left,
            "y": top,
            "width": right - left,
            "height": bottom - top,
        }
        y += 64
    return image, boxes


def main() -> int:
    image, boxes = make_screen()
    out = ROOT / "docs" / "canned_screen.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out)
    print(json.dumps({"image": str(out), "size": list(SIZE), "labels": boxes},
                     indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
