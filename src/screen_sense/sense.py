"""Screen sense: OCR a screen image and find a criterion in it.

Steps 3 to 5 of the article's eight-step loop. The article's code
samples were produced with earlier AI tools and do not run as-is; the
failures are in those samples, a degraded copy of the work, not in the
method described. This module reconstructs the method faithfully:

* The samples pass raw downloaded bytes to ``Image.open``; a file path
  or a ``BytesIO`` stream is required. This module loads from a path.
* The samples describe ``pytesseract.image_to_string`` as "defined
  earlier" but never define it. This module uses ``pytesseract`` plus
  ``image_to_data`` so every match carries its bounding box.
* The samples set ``best_match`` to an image URL string and pass it
  to ``locateOnScreen``, which needs a local image file. Here the match
  is a word with a bounding box on the loaded screen image, and the
  template handed to the locator is a crop of that box (see act.py).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

import pytesseract
from PIL import Image

# Tesseract's OpenMP threads busy-wait under a CPU quota and crawl:
# measured on this project's canned screen, 49 s wall without the
# limit, 1.6 s with it, identical output. Cap the threads so OCR
# stays fast on quota-limited machines. Results are unchanged.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")


@dataclass
class OcrWord:
    """One OCR word with its bounding box on the screen image."""

    text: str
    x: int
    y: int
    width: int
    height: int
    confidence: float

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)

    def as_dict(self) -> dict:
        return {
            "text": self.text,
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "confidence": round(self.confidence, 1),
            "center": list(self.center),
        }


# Tall images are OCRed in horizontal tiles. Tesseract's layout
# analysis on one very tall canvas is superlinear: measured on this
# project's demo page as a 1000x9192 screenshot, one pass took 110 s;
# tiles of 1600 px with a 100 px overlap took 58 s and found the same
# words (boxes offset back into full-image coordinates; duplicates
# from the overlap are merged). Short images take the single-pass
# path, unchanged.
TILE_HEIGHT = 1600
TILE_OVERLAP = 100


def _words_from_data(data: dict, y_offset: int) -> list[OcrWord]:
    words: list[OcrWord] = []
    for i, text in enumerate(data["text"]):
        text = text.strip()
        if not text:
            continue
        try:
            confidence = float(data["conf"][i])
        except (ValueError, TypeError):
            confidence = -1.0
        words.append(
            OcrWord(
                text=text,
                x=int(data["left"][i]),
                y=int(data["top"][i]) + y_offset,
                width=int(data["width"][i]),
                height=int(data["height"][i]),
                confidence=confidence,
            )
        )
    return words


def _ocr_image_words(image: Image.Image) -> list[OcrWord]:
    data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
    return _words_from_data(data, 0)


def ocr_words(image_path: str) -> list[OcrWord]:
    """Run Tesseract on ``image_path`` and return every word with a box.

    Images taller than ``TILE_HEIGHT`` are read in overlapping
    horizontal tiles (see the note above); every returned box is in
    full-image coordinates either way.
    """
    image = Image.open(image_path)
    if image.height <= TILE_HEIGHT + TILE_OVERLAP:
        return _ocr_image_words(image)
    words: list[OcrWord] = []
    y = 0
    while y < image.height:
        height = min(TILE_HEIGHT, image.height - y)
        tile = image.crop((0, y, image.width, y + height))
        for word in _ocr_image_words(tile):
            word.y += y
            duplicate = any(
                kept.text == word.text
                and abs(kept.center[0] - word.center[0]) <= 8
                and abs(kept.center[1] - word.center[1]) <= 8
                for kept in words
            )
            if not duplicate:
                words.append(word)
        if y + height >= image.height:
            break
        y += TILE_HEIGHT - TILE_OVERLAP
    return words


def ocr_text(image_path: str) -> str:
    """Plain OCR text of ``image_path`` (step 4 of the loop)."""
    return pytesseract.image_to_string(Image.open(image_path))


def find_criterion(
    words: list[OcrWord], criterion: str, regex: bool = False
) -> OcrWord | None:
    """Find the best match for ``criterion`` among OCR words.

    Substring match (case-insensitive) by default, or a regex search
    with ``regex=True``. Best match is the highest-confidence match,
    first occurrence breaking ties. Returns None when nothing matches.
    """
    matches: list[OcrWord] = []
    if regex:
        pattern = re.compile(criterion, re.IGNORECASE)
        matches = [w for w in words if pattern.search(w.text)]
    else:
        needle = criterion.lower()
        matches = [w for w in words if needle in w.text.lower()]
    if not matches:
        return None
    return max(matches, key=lambda w: (w.confidence, -words.index(w)))
