"""Tests for the browser driver and goal mode (browser.py).

These drive a real headless Chromium (Playwright over CDP) against
pages served locally from this repo. The class skips with a stated
reason only when no Chromium can be launched in the environment.
"""

import functools
import http.server
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _probe_chromium() -> tuple[bool, str]:
    try:
        from playwright.sync_api import sync_playwright

        from screen_sense.browser import _launch
    except Exception as exc:  # playwright not installed
        return False, f"playwright unavailable: {exc}"
    try:
        with sync_playwright() as pw:
            browser = _launch(pw, headless=True)
            browser.close()
        return True, ""
    except Exception as exc:
        return False, f"chromium cannot launch: {exc}"


CHROMIUM_OK, CHROMIUM_REASON = _probe_chromium()


@unittest.skipUnless(CHROMIUM_OK, f"browser driver unavailable: {CHROMIUM_REASON}")
class TestBrowserDriver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = functools.partial(
            http.server.SimpleHTTPRequestHandler, directory=str(ROOT)
        )
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.demo_url = f"http://127.0.0.1:{cls.port}/docs/index.html"
        cls.goal_url = f"http://127.0.0.1:{cls.port}/tests/goal_test_page.html"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_open_waits_for_async_layout_to_settle(self):
        """open() returns only after asynchronous rendering settles:
        the settle test page grows by 2600 px after a slow fetch, and
        the sensed height must include the late block (v1.1.1: without
        the settle wait, the same word's OCR box landed 1 px apart on
        successive runs of the demo page)."""
        import time as time_mod

        from screen_sense.browser import BrowserSession

        class SlowHandler(http.server.SimpleHTTPRequestHandler):
            def do_GET(self):
                if self.path.endswith("slow.json"):
                    time_mod.sleep(1.2)
                    body = b"{}"
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                super().do_GET()

        handler = functools.partial(SlowHandler, directory=str(ROOT))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = (f"http://127.0.0.1:{server.server_address[1]}"
                   "/tests/settle_test_page.html")
            with BrowserSession() as session:
                session.open(url)
                height = session.page.evaluate(
                    "document.documentElement.scrollHeight"
                )
            self.assertGreater(height, 2400)
        finally:
            server.shutdown()

    def test_driver_dry_run_locates_without_clicking(self):
        from screen_sense.browser import run_browser_loop

        result = run_browser_loop(self.demo_url, "Settings")
        self.assertIsNotNone(result.loop.match)
        self.assertIsNotNone(result.loop.located)
        self.assertGreaterEqual(result.loop.located.score, 0.99)
        self.assertFalse(result.loop.clicked)
        self.assertEqual(result.page_clicks, [])

    def test_driver_click_is_received_by_the_page(self):
        from screen_sense.browser import run_browser_loop

        result = run_browser_loop(
            self.demo_url, "Settings", click=True, region=(0, 0, 2000, 6000)
        )
        self.assertTrue(result.loop.clicked)
        self.assertEqual(len(result.page_clicks), 1)

    def test_goal_mode_dry_run_clicks_nothing(self):
        from screen_sense.browser import run_goal_mode
        from screen_sense.goals import parse_goal

        goals = [parse_goal("open the settings panel", expect="Save")]
        record = run_goal_mode(self.goal_url, goals, execute=False)
        self.assertTrue(record["success"])
        act_steps = [s for s in record["steps"] if s["step"] == "act-verify"]
        self.assertEqual(act_steps, [])

    def test_goal_mode_executes_connected_goals_in_derived_order(self):
        """Two connected goals given in the wrong order: the planner
        orders them, the agent executes both, both outcomes verify."""
        from screen_sense.browser import run_goal_mode
        from screen_sense.goals import parse_goal

        goals = [
            parse_goal("click the save button in the settings panel",
                       expect="Saved"),
            parse_goal("open the settings panel", expect="Save"),
        ]
        record = run_goal_mode(
            self.goal_url, goals, execute=True, topic="music production",
            seed=7,
        )
        self.assertEqual(record["order"], [1, 0])
        self.assertEqual(len(record["graph"]["edges"]), 1)
        self.assertTrue(record["success"])
        verified = [
            s for s in record["steps"]
            if s["step"] == "act-verify" and s["verified"]
        ]
        self.assertEqual(len(verified), 2)
        self.assertEqual(record["generated"]["title"], "Music Production")
        self.assertTrue(record["generated"]["traceable"])


if __name__ == "__main__":
    unittest.main()
