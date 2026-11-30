"""Record the browser driver run and the goal mode run.

Serves this repo locally and records, into results/:

* ``browser_run.json``: the eight-step loop in a real Chromium
  against the demo page (docs/index.html), dry run and click run,
  with the located box, score, and the click the page itself
  received.
* ``goal_run.json``: a goal mode run against the goal test page
  (tests/goal_test_page.html) with a topic for the language step and
  two connected goals given in the wrong order. The record carries
  the parsed goals, the goal graph, the derived order, and the
  step-by-step execution with both verifications.

Usage: python scripts/record_browser_run.py
"""

import functools
import http.server
import json
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from screen_sense.browser import run_browser_loop, run_goal_mode  # noqa: E402
from screen_sense.goals import parse_goal  # noqa: E402


def main() -> int:
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(ROOT)
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        demo_url = f"http://127.0.0.1:{port}/docs/index.html"
        dry = run_browser_loop(demo_url, "Settings")
        clicked = run_browser_loop(
            demo_url, "Settings", click=True, region=(0, 0, 2000, 6000)
        )
        browser_record = {
            "target": "docs/index.html served locally",
            "criterion": "Settings",
            "dry_run": dry.as_dict(),
            "click_run": clicked.as_dict(),
        }
        (ROOT / "results" / "browser_run.json").write_text(
            json.dumps(browser_record, indent=1), encoding="utf-8"
        )
        print("browser_run.json: dry located "
              f"{dry.loop.located.as_dict() if dry.loop.located else None}, "
              f"click page_clicks {clicked.page_clicks}")

        goal_url = f"http://127.0.0.1:{port}/tests/goal_test_page.html"
        goals = [
            parse_goal("click the save button in the settings panel",
                       expect="Saved"),
            parse_goal("open the settings panel", expect="Save"),
        ]
        goal_record = run_goal_mode(
            goal_url, goals, execute=True, topic="music production", seed=7
        )
        goal_record["target"] = "tests/goal_test_page.html served locally"
        (ROOT / "results" / "goal_run.json").write_text(
            json.dumps(goal_record, indent=1), encoding="utf-8"
        )
        print(f"goal_run.json: order {goal_record['order']}, "
              f"success {goal_record['success']}")
        return 0 if goal_record["success"] else 1
    finally:
        server.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
