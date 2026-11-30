"""Browser driver: the see-and-click loop inside a real web browser.

The article (edition 158, May 9, 2023) described sensing a screen and
moving a mouse to click what was found. Browser automation does the
same thing inside a browser window: the page is rendered by Chromium,
a screenshot is taken, and mouse input is dispatched through the
browser's own input pipeline (the Chrome DevTools Protocol Input
domain, the same channel VM and browser automation tools use). This
module runs the repo's eight-step loop against that screen: OCR the
screenshot, find the criterion, locate it by normalized
cross-correlation, then move and click through CDP mouse events.

Driver choice: Playwright over CDP. Compared for this situation:
Selenium needs a separate chromedriver binary kept in lockstep with
the browser and adds a second moving part; raw CDP over a websocket
means hand-rolling the protocol, session management, and screenshot
decoding, which is maintenance this tool does not need. Playwright
speaks CDP to Chromium natively, its mouse API dispatches real
``Input.dispatchMouseEvent`` events (not DOM-synthesized clicks), and
it installs and runs headless in this project's environment. The
loop, OCR, and locator are the repo's own; Playwright only supplies
the browser screen and its input pipeline.

Sensing uses a full-page screenshot, so content below the fold is
seen. Mouse events take viewport coordinates, so before a move or
click the page is scrolled to bring the located point into view and
the point is translated; the scroll and translation are recorded in
the steps. Dry run is the default here too: locate and report. A
click needs ``click=True`` and a region, enforced exactly as on the
desktop path.
"""

from __future__ import annotations

import io
import os
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from .act import (
    CLICK_BUTTON,
    CLICK_COUNT,
    DEFAULT_THRESHOLD,
    MOVE_DURATION,
    LoopResult,
    Screen,
    ncc_locate,
)
from .sense import find_criterion, ocr_words

DEFAULT_VIEWPORT = (1000, 900)

_CLICK_RECORDER = """
window.__screenSenseClicks = [];
document.addEventListener('click', (e) => {
  window.__screenSenseClicks.push([e.clientX, e.clientY]);
}, true);
"""


def ease_in_out_quad(t: float) -> float:
    """The article's tween: PyAutoGUI's easeInOutQuad."""
    return 2 * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 2) / 2


def find_chromium_executable() -> str | None:
    """Locate a Chromium binary Playwright can drive.

    Order: ``SCREEN_SENSE_CHROMIUM`` env var, then the Playwright
    browser cache (``~/.cache/ms-playwright``), newest first. Returns
    None when nothing is found, in which case Playwright's default
    resolution is used.
    """
    env = os.environ.get("SCREEN_SENSE_CHROMIUM")
    if env and Path(env).exists():
        return env
    cache = Path.home() / ".cache" / "ms-playwright"
    candidates = sorted(
        list(cache.glob("chromium-*/chrome-linux64/chrome"))
        + list(cache.glob("chromium-*/chrome-linux/chrome")),
        reverse=True,
    )
    return str(candidates[0]) if candidates else None


def _launch(pw, headless: bool, executable_path: str | None = None):
    """Launch Chromium, falling back to a cached binary if needed."""
    kwargs = {"headless": headless}
    if executable_path:
        kwargs["executable_path"] = executable_path
    try:
        return pw.chromium.launch(**kwargs)
    except Exception:
        fallback = find_chromium_executable()
        if fallback and fallback != executable_path:
            return pw.chromium.launch(headless=headless, executable_path=fallback)
        raise


class BrowserScreen(Screen):
    """A browser page as a Screen: screenshot, CDP mouse move, click.

    Coordinates are viewport coordinates, as CDP mouse events take.
    The move interpolates along an easeInOutQuad path over
    ``MOVE_DURATION`` seconds (the article's 0.5), dispatching real
    mouse moves through the browser's input pipeline; the click is a
    CDP mouse press and release at the point.
    """

    def __init__(self, page) -> None:
        self._page = page
        self._pos = (0, 0)

    def screenshot(self) -> Image.Image:
        data = self._page.screenshot(full_page=True)
        image = Image.open(io.BytesIO(data))
        image.load()
        return image

    def move_to(self, x: int, y: int) -> None:
        start_x, start_y = self._pos
        steps = 25
        started = time.monotonic()
        for i in range(1, steps + 1):
            t = ease_in_out_quad(i / steps)
            nx = round(start_x + (x - start_x) * t)
            ny = round(start_y + (y - start_y) * t)
            self._page.mouse.move(nx, ny)
            target = started + MOVE_DURATION * (i / steps)
            delay = target - time.monotonic()
            if delay > 0:
                time.sleep(delay)
        self._pos = (x, y)

    def click(self, x: int, y: int) -> None:
        self._page.mouse.click(x, y, button=CLICK_BUTTON, click_count=CLICK_COUNT)
        self._pos = (x, y)


def scroll_point_into_view(page, x: int, y: int) -> tuple[int, int]:
    """Scroll so (x, y) in page coordinates is visible; return the
    equivalent viewport coordinates for mouse events."""
    viewport = page.viewport_size
    page.evaluate(
        "([px, py, vh]) => window.scrollTo(0, Math.max(0, py - Math.floor(vh / 2)))",
        [x, y, viewport["height"]],
    )
    page.wait_for_timeout(150)
    scroll_y = page.evaluate("window.scrollY")
    return (x, y - int(scroll_y))


def run_loop_on_page(
    page,
    screen: BrowserScreen,
    criterion: str,
    click: bool = False,
    region: tuple[int, int, int, int] | str | None = None,
    threshold: float = DEFAULT_THRESHOLD,
) -> LoopResult:
    """The eight-step loop against the page's current state.

    Mirrors ``act.run_loop`` step for step, with browser sensing: the
    screen is a full-page screenshot of the live page. Region checks
    use page coordinates; ``region="page"`` means the whole page,
    which is goal mode's bound. Steps 7 and 8 run only when ``click``
    is True and the point falls inside ``region``.
    """
    steps: list[str] = [
        "1. image search: skipped (target page supplied)",
        "2. download: skipped (target page supplied)",
    ]
    shot = screen.screenshot()
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as handle:
        shot.save(handle.name)
        image_path = handle.name
    try:
        steps.append(
            f"3. captured page screenshot ({shot.width}x{shot.height})"
        )
        if region == "page":
            region = (0, 0, shot.width, shot.height)
            steps.append("region: the page itself (goal mode bound)")
        words = ocr_words(image_path)
        text = " ".join(w.text for w in words)
        steps.append(f"4. OCR read {len(words)} words")
        match = find_criterion(words, criterion)
        if match is None:
            steps.append(f"5. no match for criterion {criterion!r}")
            return LoopResult(criterion, text, None, None, False, None, None, steps)
        steps.append(
            f"5. best match {match.text!r} at box "
            f"({match.x}, {match.y}, {match.width}, {match.height})"
        )
        template = shot.crop(
            (match.x, match.y, match.x + match.width, match.y + match.height)
        )
        located = ncc_locate(template, shot, threshold=threshold)
        if located is None:
            steps.append(
                f"6. template not located on page at threshold {threshold}"
            )
            return LoopResult(criterion, text, match, None, False, None, None, steps)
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
            return LoopResult(criterion, text, match, located, False, point, point, steps)
        if region is None:
            steps.append("7-8. click refused: --click needs --region")
            return LoopResult(criterion, text, match, located, False, point, point, steps)
        rx, ry, rw, rh = region
        if not (rx <= point[0] < rx + rw and ry <= point[1] < ry + rh):
            steps.append(
                f"7-8. click refused: point {point} outside region "
                f"({rx}, {ry}, {rw}, {rh})"
            )
            return LoopResult(criterion, text, match, located, False, point, point, steps)
        vx, vy = scroll_point_into_view(page, *point)
        steps.append(f"7. scrolled; moving to viewport point ({vx}, {vy}) "
                     f"in {MOVE_DURATION}s")
        screen.move_to(vx, vy)
        screen.click(vx, vy)
        steps.append(f"8. clicked {CLICK_BUTTON} button, {CLICK_COUNT} click")
        return LoopResult(criterion, text, match, located, True, point, point, steps)
    finally:
        os.unlink(image_path)


@dataclass
class BrowserLoopResult:
    """A loop run inside a browser, plus what the page itself saw."""

    url: str
    loop: LoopResult
    page_clicks: list = field(default_factory=list)
    element_at_point: str | None = None

    def as_dict(self) -> dict:
        data = self.loop.as_dict()
        data["url"] = self.url
        data["page_clicks"] = self.page_clicks
        data["element_at_point"] = self.element_at_point
        return data


def element_at_page_point(page, x: int, y: int) -> str | None:
    """Describe the element at a page point (scrolls it into view)."""
    vx, vy = scroll_point_into_view(page, x, y)
    return page.evaluate(
        """([x, y]) => {
          const el = document.elementFromPoint(x, y);
          if (!el) return null;
          const text = (el.textContent || '').trim().slice(0, 60);
          return el.tagName.toLowerCase() + (text ? ': ' + text : '');
        }""",
        [vx, vy],
    )


class BrowserSession:
    """One Chromium, one page, with the click recorder installed."""

    def __init__(
        self,
        headless: bool = True,
        viewport: tuple[int, int] = DEFAULT_VIEWPORT,
        executable_path: str | None = None,
    ) -> None:
        self._headless = headless
        self._viewport = viewport
        self._executable_path = executable_path
        self._pw = None
        self.browser = None
        self.page = None
        self.screen: BrowserScreen | None = None

    def __enter__(self) -> "BrowserSession":
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self.browser = _launch(
            self._pw, headless=self._headless,
            executable_path=self._executable_path,
        )
        self.page = self.browser.new_page(
            viewport={"width": self._viewport[0], "height": self._viewport[1]},
            device_scale_factor=1,
        )
        self.page.add_init_script(_CLICK_RECORDER)
        self.screen = BrowserScreen(self.page)
        return self

    def __exit__(self, *exc) -> None:
        try:
            if self.browser is not None:
                self.browser.close()
        finally:
            if self._pw is not None:
                self._pw.stop()

    def open(self, url: str) -> None:
        self.page.goto(url)
        self.page.wait_for_timeout(300)
        self.wait_for_settle()

    def wait_for_settle(self, timeout_ms: int = 15000) -> None:
        """Wait until the page's layout stops changing.

        A screen sensor reads a rendered page; screenshotting while
        asynchronous content is still rendering makes the sensed
        layout depend on timing (measured on this project's demo
        page: the same word's OCR box landed 1 px apart on successive
        runs). Wait for network idle, then poll the page height until
        three consecutive reads, 250 ms apart, agree, or the timeout
        passes.
        """
        try:
            self.page.wait_for_load_state("networkidle", timeout=timeout_ms)
        except Exception:
            pass
        deadline = time.monotonic() + timeout_ms / 1000
        last = None
        stable = 0
        while time.monotonic() < deadline:
            try:
                height = self.page.evaluate(
                    "document.documentElement.scrollHeight"
                )
            except Exception:
                return
            if height == last:
                stable += 1
                if stable >= 2:
                    return
            else:
                last = height
                stable = 0
            self.page.wait_for_timeout(250)

    def page_clicks(self) -> list:
        return self.page.evaluate("window.__screenSenseClicks || []")


def run_browser_loop(
    url: str,
    criterion: str,
    click: bool = False,
    region: tuple[int, int, int, int] | None = None,
    threshold: float = DEFAULT_THRESHOLD,
    headless: bool = True,
    viewport: tuple[int, int] = DEFAULT_VIEWPORT,
    executable_path: str | None = None,
) -> BrowserLoopResult:
    """Run the eight-step loop in a real Chromium at ``url``.

    Dry run unless ``click`` and ``region`` are given, exactly as on
    the desktop path. A click recorder is injected before navigation
    so a dispatched click is confirmed by the page itself, and the
    element at the click point is recorded.
    """
    with BrowserSession(
        headless=headless, viewport=viewport, executable_path=executable_path
    ) as session:
        session.open(url)
        result = run_loop_on_page(
            session.page,
            session.screen,
            criterion,
            click=click,
            region=region,
            threshold=threshold,
        )
        element = None
        if result.would_click_at:
            element = element_at_page_point(session.page, *result.would_click_at)
        return BrowserLoopResult(
            url=url,
            loop=result,
            page_clicks=session.page_clicks(),
            element_at_point=element,
        )


def run_goal_mode(
    url: str,
    goals: list,
    execute: bool = False,
    topic: str | None = None,
    seed: int | None = None,
    max_attempts: int = 3,
    threshold: float = DEFAULT_THRESHOLD,
    headless: bool = True,
    viewport: tuple[int, int] = DEFAULT_VIEWPORT,
    executable_path: str | None = None,
) -> dict:
    """Goal mode: run the whole chain unsupervised, and verify it.

    The chain is the article's proposition in functional form. Given
    goals, the language layer parses each statement into noun phrases
    and verb phrases and derives the execution order from the goal
    graph (see ``goals.py``). When ``topic`` is given, the same layer
    first generates text on the topic, sourced the generator's way:
    its bundled corpus for a bundled topic, DuckDuckGo automatically
    for any other topic (the language step). Then, for each goal in the derived order, the
    agent opens the page, senses it (screenshot plus OCR), locates
    the goal's criterion, moves, and clicks through CDP, and then
    verifies the outcome: the page must have received the click, and
    when the goal names an ``expect`` text, that text must be present
    in a fresh OCR read of the page after the click. A goal whose
    locate step misses is retried up to ``max_attempts`` times; a
    click that lands but does not verify is recorded as a failure,
    never blindly retried.

    Bounds: the agent acts only on the given page and only on the
    given goals. It never types, so it cannot enter credentials, and
    it has no purchase path: it clicks located words, nothing else.
    Dry run is the default; real clicks require ``execute=True``.

    Returns the step-by-step run record as a dict.
    """
    from . import generator as gen
    from .goals import execution_order

    record: dict = {
        "mode": "goal",
        "url": url,
        "execute": execute,
        "topic": topic,
        "max_attempts": max_attempts,
        "goals": [g.as_dict() for g in goals],
        "steps": [],
    }
    steps: list[dict] = record["steps"]

    if topic is not None:
        source_text, source_kind = gen.source_text_for_topic(topic, use_web=None)
        generated = gen.generate_text(topic, source_text, count=5, seed=seed)
        record["generated"] = {
            "title": generated.title,
            "source": source_kind,
            "sentences": [s.sentence for s in generated.sentences],
            "traceable": gen.verify_traceability(generated, source_text),
        }
        steps.append({
            "step": "language",
            "goal": None,
            "action": f"generated text on topic {topic!r}",
            "observed": f"{len(generated.sentences)} sentences from {source_kind}",
            "verified": record["generated"]["traceable"],
        })

    order, edges = execution_order(goals)
    record["graph"] = {"edges": [e.as_dict() for e in edges]}
    record["order"] = order
    steps.append({
        "step": "plan",
        "goal": None,
        "action": "parsed goals with the NLTK phrase pipeline and "
                  "derived the execution order from the goal graph",
        "observed": f"{len(edges)} edge(s); order {order}",
        "verified": None,
    })

    success = True
    with BrowserSession(
        headless=headless, viewport=viewport, executable_path=executable_path
    ) as session:
        session.open(url)
        steps.append({
            "step": "open",
            "goal": None,
            "action": f"opened {url}",
            "observed": "page loaded",
            "verified": None,
        })
        for goal_index in order:
            goal = goals[goal_index]
            goal_done = False
            for attempt in range(1, max_attempts + 1):
                clicks_before = len(session.page_clicks())
                result = run_loop_on_page(
                    session.page,
                    session.screen,
                    goal.criterion,
                    click=execute,
                    region="page" if execute else None,
                    threshold=threshold,
                )
                if result.match is None or result.located is None:
                    steps.append({
                        "step": "sense-locate",
                        "goal": goal_index,
                        "attempt": attempt,
                        "action": f"looked for {goal.criterion!r}",
                        "observed": "criterion not found or not located; "
                                    + (result.steps[-1] if result.steps else ""),
                        "verified": False,
                    })
                    continue
                if not execute:
                    steps.append({
                        "step": "sense-locate",
                        "goal": goal_index,
                        "attempt": attempt,
                        "action": f"located {goal.criterion!r} (dry run)",
                        "observed": f"match {result.match.as_dict()}, located "
                                    f"{result.located.as_dict()}, would click "
                                    f"at {list(result.would_click_at)}",
                        "verified": None,
                    })
                    goal_done = True
                    break
                if not result.clicked:
                    steps.append({
                        "step": "act",
                        "goal": goal_index,
                        "attempt": attempt,
                        "action": f"click for {goal.criterion!r} refused",
                        "observed": result.steps[-1] if result.steps else "",
                        "verified": False,
                    })
                    break
                clicks_after = session.page_clicks()
                click_received = len(clicks_after) > clicks_before
                expect_found = None
                if goal.expect:
                    shot = session.screen.screenshot()
                    with tempfile.NamedTemporaryFile(
                        suffix=".png", delete=False
                    ) as handle:
                        shot.save(handle.name)
                        verify_path = handle.name
                    try:
                        post_text = " ".join(
                            w.text for w in ocr_words(verify_path)
                        )
                    finally:
                        os.unlink(verify_path)
                    expect_found = goal.expect.lower() in post_text.lower()
                verified = click_received and (expect_found is not False)
                steps.append({
                    "step": "act-verify",
                    "goal": goal_index,
                    "attempt": attempt,
                    "action": f"moved and clicked {goal.criterion!r} at "
                              f"{list(result.would_click_at)} through CDP",
                    "observed": f"page received click: {click_received}; "
                                f"expected text {goal.expect!r} found after "
                                f"click: {expect_found}",
                    "verified": verified,
                })
                goal_done = verified
                break
            if not goal_done:
                success = False
                steps.append({
                    "step": "goal-failed",
                    "goal": goal_index,
                    "action": f"goal not completed: {goal.statement!r}",
                    "observed": f"gave up after {max_attempts} locate "
                                "attempt(s) or a failed verification",
                    "verified": False,
                })
    record["success"] = success
    return record
