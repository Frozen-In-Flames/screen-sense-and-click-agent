"""Tests for sense and act, with the negative controls from the sheet.

Controls: OCR check on a synthetic screen image, absent-criterion check
(no click, nonzero exit), dry-run check (click path never called without
--click, asserted against the fake screen), decoy check (template
matcher does not match a different image).
"""

import os
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw, ImageFont

from screen_sense.act import FakeScreen, ncc_locate, run_loop
from screen_sense.sense import find_criterion, ocr_words

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
LABELS = ["Settings", "Files", "Music", "Photos"]


def make_screen(labels=None, size=(800, 400)):
    """Draw a synthetic screen: a title bar and a column of menu labels.

    Returns (image, boxes) where boxes maps each label to its drawn
    (x, y, width, height) box.
    """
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
        boxes[label] = (left, top, right - left, bottom - top)
        y += 64
    return image, boxes


def save_temp(image, suffix=".png"):
    handle = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    image.save(handle.name)
    handle.close()
    return handle.name


class TestTiledOcr(unittest.TestCase):
    """Tall images are OCRed in tiles; boxes stay in full-image
    coordinates and overlap duplicates are merged (v1.1.1: the demo
    page as a screenshot is 1000x9192, and one Tesseract pass over it
    took 110 s against 58 s tiled)."""

    def test_words_found_across_tiles_with_full_image_boxes(self):
        image = Image.new("RGB", (800, 3600), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(FONT_PATH, 28)
        draw.text((60, 100), "Settings", fill="black", font=font)
        draw.text((60, 3300), "Settings", fill="black", font=font)
        path = save_temp(image)
        try:
            words = ocr_words(path)
        finally:
            os.unlink(path)
        matches = [w for w in words if "settings" in w.text.lower()]
        self.assertGreaterEqual(len(matches), 2)
        ys = sorted(w.y for w in matches)
        self.assertLess(ys[0], 400)
        self.assertGreater(ys[-1], 3000)


class TestSense(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image, cls.boxes = make_screen()
        cls.path = save_temp(cls.image)

    @classmethod
    def tearDownClass(cls):
        os.unlink(cls.path)

    def test_ocr_finds_seeded_text_with_box(self):
        """OCR check: seeded text is found with its bounding box."""
        words = ocr_words(self.path)
        texts = [w.text for w in words]
        self.assertIn("Settings", texts)
        self.assertIn("Music", texts)
        match = find_criterion(words, "Settings")
        self.assertIsNotNone(match)
        x, y, w, h = self.boxes["Settings"]
        cx, cy = match.center
        self.assertTrue(x - 10 <= cx <= x + w + 10)
        self.assertTrue(y - 10 <= cy <= y + h + 10)

    def test_absent_criterion_yields_no_match(self):
        """Absent-criterion check: a word not on the screen matches nothing."""
        words = ocr_words(self.path)
        self.assertIsNone(find_criterion(words, "Zebra"))
        self.assertIsNone(find_criterion(words, "SettingsX"))


class TestAct(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image, cls.boxes = make_screen()
        cls.path = save_temp(cls.image)
        cls.decoy, _ = make_screen(labels=["Calendar", "Mail", "Notes", "Maps"])
        cls.decoy_path = save_temp(cls.decoy)

    @classmethod
    def tearDownClass(cls):
        os.unlink(cls.path)
        os.unlink(cls.decoy_path)

    def test_dry_run_never_clicks(self):
        """Dry-run check: no move/click calls without --click."""
        screen = FakeScreen(self.image)
        result = run_loop(screen, self.path, "Settings", click=False)
        self.assertIsNotNone(result.match)
        self.assertIsNotNone(result.located)
        self.assertFalse(result.clicked)
        self.assertEqual(screen.moves, [])
        self.assertEqual(screen.clicks, [])
        self.assertIsNotNone(result.would_click_at)

    def test_click_with_region_clicks_once_at_center(self):
        screen = FakeScreen(self.image)
        result = run_loop(
            screen, self.path, "Settings",
            click=True, region=(0, 0, 800, 400),
        )
        self.assertTrue(result.clicked)
        self.assertEqual(len(screen.clicks), 1)
        self.assertEqual(len(screen.moves), 1)
        self.assertEqual(screen.clicks[0], result.located.center)
        self.assertEqual(screen.moves[0], result.located.center)

    def test_click_refused_without_region(self):
        screen = FakeScreen(self.image)
        result = run_loop(screen, self.path, "Settings", click=True)
        self.assertFalse(result.clicked)
        self.assertEqual(screen.clicks, [])

    def test_click_refused_outside_region(self):
        screen = FakeScreen(self.image)
        result = run_loop(
            screen, self.path, "Settings",
            click=True, region=(400, 0, 400, 400),
        )
        self.assertFalse(result.clicked)
        self.assertEqual(screen.clicks, [])

    def test_absent_criterion_no_click_nonzero_exit(self):
        """Absent-criterion check at the loop level and the CLI level."""
        screen = FakeScreen(self.image)
        result = run_loop(screen, self.path, "Zebra", click=True,
                          region=(0, 0, 800, 400))
        self.assertIsNone(result.match)
        self.assertFalse(result.clicked)
        self.assertEqual(screen.clicks, [])
        proc = subprocess.run(
            [sys.executable, "-m", "screen_sense", "act",
             "--image", self.path, "--find", "Zebra"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(proc.returncode, 0)

    def test_template_located_at_exact_spot(self):
        x, y, w, h = self.boxes["Music"]
        template = self.image.crop((x, y, x + w, y + h))
        located = ncc_locate(template, self.image)
        self.assertIsNotNone(located)
        self.assertEqual((located.x, located.y), (x, y))
        self.assertGreaterEqual(located.score, 0.99)

    def test_decoy_template_does_not_match(self):
        """Decoy check: a template from another screen does not match."""
        dx, dy, dw, dh = (60, 80, 200, 40)
        decoy_template = self.decoy.crop((dx, dy, dx + dw, dy + dh))
        self.assertIsNone(ncc_locate(decoy_template, self.image))

    def test_decoy_word_template_does_not_match(self):
        x, y, w, h = self.boxes["Settings"]
        template = self.image.crop((x, y, x + w, y + h))
        self.assertIsNone(ncc_locate(template, self.decoy))


if __name__ == "__main__":
    unittest.main()
