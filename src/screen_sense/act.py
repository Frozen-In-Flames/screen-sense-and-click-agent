"""Screen act: template matching and the eight-step see-and-click loop.

The article's steps 6 to 8 use ``PyAutoGUI.locateOnScreen`` with
``confidence=0.9``, ``moveTo`` with ``duration=0.5`` and
``tween=easeInOutQuad``, and ``click`` with ``button='left'`` and
``clicks=1``. This module keeps those exact parameters and adds the
safety the published samples (produced with earlier AI tools, a
degraded copy of the work) omit:

* Dry run is the default: locate and report, never click.
* A real click needs an explicit ``--click`` flag AND a target region
  (``--region x,y,w,h``); the click point must fall inside that region
  or the click is refused.
* The tool never runs unsupervised against a live desktop; the README
  states this.

Template matching is NumPy normalized cross-correlation (no OpenCV
dependency; PyAutoGUI's confidence matching needs OpenCV, which this
tool does not take on). Correlation uses FFT plus integral images so a
full-screen search stays light on memory.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from .sense import OcrWord, find_criterion, ocr_words

MOVE_DURATION = 0.5
CLICK_BUTTON = "left"
CLICK_COUNT = 1
DEFAULT_THRESHOLD = 0.9


@dataclass
class LocatedBox:
    """A template match: top-left corner, size, and NCC score."""

    x: int
    y: int
    width: int
    height: int
    score: float

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)

    def as_dict(self) -> dict:
        return {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "score": round(self.score, 4),
            "center": list(self.center),
        }


def _integral(image: np.ndarray) -> np.ndarray:
    padded = np.pad(image, ((1, 0), (1, 0)))
    return np.cumsum(np.cumsum(padded, axis=0), axis=1)


def _window_sums(integral: np.ndarray, h: int, w: int) -> np.ndarray:
    return (
        integral[h:, w:]
        - integral[:-h, w:]
        - integral[h:, :-w]
        + integral[:-h, :-w]
    )


def ncc_locate(
    template: Image.Image, image: Image.Image, threshold: float = DEFAULT_THRESHOLD
) -> LocatedBox | None:
    """Locate ``template`` in ``image`` by normalized cross-correlation.

    Returns the best match at or above ``threshold`` (default 0.9, the
    article's confidence), else None. A near-constant template falls back
    to exact matching by mean absolute difference, since NCC is
    undefined when the template has zero variance.
    """
    t = np.asarray(template.convert("L"), dtype=np.float64)
    img = np.asarray(image.convert("L"), dtype=np.float64)
    th, tw = t.shape
    ih, iw = img.shape
    if th > ih or tw > iw:
        return None
    n = th * tw
    t_mean = t.mean()
    t_std = t.std()
    if t_std < 1e-6:
        # Constant template: score by mean absolute difference instead,
        # computed in row chunks so a full-screen search stays light.
        from numpy.lib.stride_tricks import sliding_window_view

        best_score = -1.0
        best_xy = (0, 0)
        img32 = img.astype(np.float32)
        for y0 in range(0, ih - th + 1, 32):
            windows = sliding_window_view(img32, (th, tw))[y0 : y0 + 32]
            diff = np.abs(windows - np.float32(t_mean)).mean(axis=(2, 3))
            scores = 1.0 - diff / np.float32(255.0)
            flat = int(np.argmax(scores))
            y_rel, x = divmod(flat, scores.shape[1])
            if float(scores[y_rel, x]) > best_score:
                best_score = float(scores[y_rel, x])
                best_xy = (x, y0 + y_rel)
        if best_score >= threshold:
            return LocatedBox(
                x=best_xy[0], y=best_xy[1], width=tw, height=th,
                score=best_score,
            )
        return None

    # FFT cross-correlation of image and template.
    fft_shape = (ih + th - 1, iw + tw - 1)
    img_fft = np.fft.rfft2(img, fft_shape)
    t_fft = np.fft.rfft2(t[::-1, ::-1], fft_shape)
    corr = np.fft.irfft2(img_fft * t_fft, fft_shape)
    corr = corr[th - 1 : ih, tw - 1 : iw]

    # Local window means and variances via integral images.
    int_img = _integral(img)
    int_sq = _integral(img * img)
    win_sum = _window_sums(int_img, th, tw)
    win_sq_sum = _window_sums(int_sq, th, tw)
    win_mean = win_sum / n
    win_var = np.maximum(win_sq_sum / n - win_mean * win_mean, 0.0)
    win_std = np.sqrt(win_var)

    numerator = corr - n * t_mean * win_mean
    denominator = n * t_std * win_std
    with np.errstate(invalid="ignore", divide="ignore"):
        ncc = np.where(denominator > 1e-9, numerator / denominator, 0.0)
    best_idx = np.unravel_index(int(np.argmax(ncc)), ncc.shape)
    best_score = float(ncc[best_idx])
    if best_score < threshold:
        return None
    y, x = int(best_idx[0]), int(best_idx[1])
    return LocatedBox(x=x, y=y, width=tw, height=th, score=best_score)


class Screen:
    """Interface for a screen a loop can sense and act on."""

    def screenshot(self) -> Image.Image:
        raise NotImplementedError

    def move_to(self, x: int, y: int) -> None:
        raise NotImplementedError

    def click(self, x: int, y: int) -> None:
        raise NotImplementedError


@dataclass
class FakeScreen(Screen):
    """Test double: a fixed image plus a log of move/click calls.

    ``screenshot`` returns the stored image, so the loop is testable
    headless. Every move and click is recorded, never executed.
    """

    image: Image.Image
    moves: list[tuple[int, int]] = field(default_factory=list)
    clicks: list[tuple[int, int]] = field(default_factory=list)

    def screenshot(self) -> Image.Image:
        return self.image

    def move_to(self, x: int, y: int) -> None:
        self.moves.append((x, y))

    def click(self, x: int, y: int) -> None:
        self.clicks.append((x, y))


class PyAutoGUIBackend(Screen):
    """The real backend: PyAutoGUI drives the live desktop.

    Imported lazily so headless use (tests, dry runs on image files)
    never needs a display server. Only constructed when the user asks
    for a live screen.
    """

    def __init__(self) -> None:
        import pyautogui

        self._pyautogui = pyautogui

    def screenshot(self) -> Image.Image:
        return self._pyautogui.screenshot()

    def move_to(self, x: int, y: int) -> None:
        self._pyautogui.moveTo(
            x, y, duration=MOVE_DURATION, tween=self._pyautogui.easeInOutQuad
        )

    def click(self, x: int, y: int) -> None:
        self._pyautogui.click(x, y, button=CLICK_BUTTON, clicks=CLICK_COUNT)


@dataclass
class LoopResult:
    """Everything the eight-step loop observed and did."""

    criterion: str
    ocr_text: str
    match: OcrWord | None
    located: LocatedBox | None
    clicked: bool
    would_move_to: tuple[int, int] | None
    would_click_at: tuple[int, int] | None
    steps: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "criterion": self.criterion,
            "ocr_text": self.ocr_text,
            "match": self.match.as_dict() if self.match else None,
            "located": self.located.as_dict() if self.located else None,
            "clicked": self.clicked,
            "would_move_to": list(self.would_move_to)
            if self.would_move_to
            else None,
            "would_click_at": list(self.would_click_at)
            if self.would_click_at
            else None,
            "steps": self.steps,
        }


def run_loop(
    screen: Screen,
    image_path: str,
    criterion: str,
    click: bool = False,
    region: tuple[int, int, int, int] | None = None,
    regex: bool = False,
    threshold: float = DEFAULT_THRESHOLD,
    template: Image.Image | None = None,
) -> LoopResult:
    """Run the article's eight-step loop on ``image_path``.

    Steps: (1) image search and (2) download do not apply to a local
    screen image, so they are recorded as skipped; (3) load the image
    with PIL; (4) OCR it; (5) find the best match for the criterion;
    (6) locate the match on the screen by template matching; (7) move
    the mouse; (8) click. Steps 7 and 8 run only when ``click`` is True
    and the click point falls inside ``region``; otherwise the loop is
    a dry run and reports where it would have moved and clicked.
    """
    steps: list[str] = [
        "1. image search: skipped (local screen image supplied)",
        "2. download: skipped (local screen image supplied)",
    ]
    screen_image = Image.open(image_path)
    screen_image.load()  # read fully so the file handle closes promptly
    steps.append(f"3. loaded screen image {image_path} "
                 f"({screen_image.width}x{screen_image.height})")
    words = ocr_words(image_path)
    text = " ".join(w.text for w in words)
    steps.append(f"4. OCR read {len(words)} words")
    match = find_criterion(words, criterion, regex=regex)
    if match is None:
        steps.append(f"5. no match for criterion {criterion!r}")
        return LoopResult(
            criterion=criterion,
            ocr_text=text,
            match=None,
            located=None,
            clicked=False,
            would_move_to=None,
            would_click_at=None,
            steps=steps,
        )
    steps.append(
        f"5. best match {match.text!r} at box "
        f"({match.x}, {match.y}, {match.width}, {match.height})"
    )
    template_image = template or screen_image.crop(
        (match.x, match.y, match.x + match.width, match.y + match.height)
    )
    located = ncc_locate(template_image, screen_image, threshold=threshold)
    if located is None:
        steps.append("6. template not located on screen at threshold "
                     f"{threshold}")
        return LoopResult(
            criterion=criterion,
            ocr_text=text,
            match=match,
            located=None,
            clicked=False,
            would_move_to=None,
            would_click_at=None,
            steps=steps,
        )
    steps.append(
        f"6. located at ({located.x}, {located.y}) "
        f"score {located.score:.4f} (threshold {threshold})"
    )
    point = located.center
    if not click:
        steps.append(
            f"7-8. dry run: would move to {point} and click, "
            "not executed (pass --click with --region to click)"
        )
        return LoopResult(
            criterion=criterion,
            ocr_text=text,
            match=match,
            located=located,
            clicked=False,
            would_move_to=point,
            would_click_at=point,
            steps=steps,
        )
    if region is None:
        steps.append("7-8. click refused: --click needs --region")
        return LoopResult(
            criterion=criterion,
            ocr_text=text,
            match=match,
            located=located,
            clicked=False,
            would_move_to=point,
            would_click_at=point,
            steps=steps,
        )
    rx, ry, rw, rh = region
    if not (rx <= point[0] < rx + rw and ry <= point[1] < ry + rh):
        steps.append(
            f"7-8. click refused: point {point} outside region "
            f"({rx}, {ry}, {rw}, {rh})"
        )
        return LoopResult(
            criterion=criterion,
            ocr_text=text,
            match=match,
            located=located,
            clicked=False,
            would_move_to=point,
            would_click_at=point,
            steps=steps,
        )
    screen.move_to(*point)
    steps.append(f"7. moved to {point} in {MOVE_DURATION}s")
    screen.click(*point)
    steps.append(f"8. clicked {CLICK_BUTTON} button, {CLICK_COUNT} click")
    return LoopResult(
        criterion=criterion,
        ocr_text=text,
        match=match,
        located=located,
        clicked=True,
        would_move_to=point,
        would_click_at=point,
        steps=steps,
    )
