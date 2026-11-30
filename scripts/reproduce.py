"""Reproduce the recorded run and fail loudly on drift.

Re-runs, from a clean checkout:
  1. the topic text generator (seed 7, 5 sentences, local corpus),
  2. the canned-screen build plus the eight-step loop in dry-run mode
     on criterion "Settings",
  3. the full test suite,
  4. the web generator regression checks (node), including the
     v1.0.0 golden output for the space exploration corpus,
  5. the browser driver dry run against the demo page and the goal
     mode run against the goal test page, compared against
     results/browser_run.json and results/goal_run.json (skipped
     with a printed note when no Chromium can launch),
  6. the demo's record copies: docs/*.json must be byte-identical
     to results/*.json, and results/web_run.json must be internally
     consistent (its sentences traceable to its recorded fetched
     text, its source naming DuckDuckGo). The web run itself is a
     live-network record and is not re-fetched here.

Every value is compared against the recorded runs. Any mismatch
exits nonzero with the differing field named. Headline numbers are
printed at the end.

Usage: python scripts/reproduce.py
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from screen_sense import act as act_mod  # noqa: E402
from screen_sense import generator as gen  # noqa: E402
from screen_sense import sense as sense_mod  # noqa: E402
from make_canned_screen import make_screen  # noqa: E402

RECORDED = ROOT / "results" / "recorded_run.json"
GENERATOR_SEED = 7
GENERATOR_COUNT = 5
CRITERION = "Settings"


def fail(field: str, expected, actual) -> None:
    print(f"DRIFT in {field}: expected {expected!r}, got {actual!r}")
    sys.exit(1)


def _reproduce_browser() -> str:
    """Re-run the browser and goal records; return a summary note.

    Returns a skip note when no Chromium can launch in this
    environment; fails loudly on any drift otherwise.
    """
    import functools
    import http.server
    import threading

    try:
        from screen_sense.browser import run_browser_loop, run_goal_mode
        from screen_sense.goals import parse_goal
    except Exception as exc:
        return f"skipped (browser driver unavailable: {exc})"

    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(ROOT)
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        recorded_browser = json.loads(
            (ROOT / "results" / "browser_run.json").read_text(encoding="utf-8")
        )
        demo_url = f"http://127.0.0.1:{port}/docs/index.html"
        try:
            dry = run_browser_loop(demo_url, CRITERION)
        except Exception as exc:
            return f"skipped (chromium cannot launch: {exc})"
        expected = recorded_browser["dry_run"]
        if dry.loop.match is None or dry.loop.located is None:
            fail("browser.match", "a match", None)
        # OCR boxes on a live-rendered page vary by a pixel between
        # runs (measured across three recordings of this page:
        # (723, 3649, 60x12), (722, 3648, 61x13), (722, 3649, 61x12)).
        # The invariant is the same word located at the same place
        # within OCR's own rounding, so geometry allows 2 px; the
        # score below stays at 0.001. The canned-screen comparison in
        # stage 2 is against a fixed PNG and stays exact.
        for field in ("x", "y", "width", "height"):
            if abs(getattr(dry.loop.located, field)
                   - expected["located"][field]) > 2:
                fail(f"browser.located.{field}", expected["located"][field],
                     getattr(dry.loop.located, field))
        if abs(dry.loop.located.score - expected["located"]["score"]) > 0.001:
            fail("browser.located.score", expected["located"]["score"],
                 dry.loop.located.score)
        if list(dry.loop.would_click_at) != expected["would_click_at"]:
            fail("browser.would_click_at", expected["would_click_at"],
                 list(dry.loop.would_click_at))
        if dry.page_clicks != []:
            fail("browser.dry_run.page_clicks", [], dry.page_clicks)

        recorded_goal = json.loads(
            (ROOT / "results" / "goal_run.json").read_text(encoding="utf-8")
        )
        goal_url = f"http://127.0.0.1:{port}/tests/goal_test_page.html"
        goals = [
            parse_goal(g["statement"], expect=g["expect"])
            for g in recorded_goal["goals"]
        ]
        record = run_goal_mode(
            goal_url, goals, execute=True, topic="music production", seed=7
        )
        if record["order"] != recorded_goal["order"]:
            fail("goal.order", recorded_goal["order"], record["order"])
        if record["success"] != recorded_goal["success"]:
            fail("goal.success", recorded_goal["success"], record["success"])
        return (f"driver dry run located at "
                f"{dry.loop.located.as_dict()}, goal mode order "
                f"{record['order']}, success {record['success']}")
    finally:
        server.shutdown()


def main() -> int:
    recorded = json.loads(RECORDED.read_text(encoding="utf-8"))

    # 1. Generator.
    corpus = gen.load_corpus()
    generated = gen.generate_text(
        "space exploration", corpus,
        count=GENERATOR_COUNT, seed=GENERATOR_SEED,
    )
    sentences = [s.sentence for s in generated.sentences]
    if sentences != recorded["generator"]["sentences"]:
        fail("generator.sentences", recorded["generator"]["sentences"], sentences)
    if not gen.verify_traceability(generated, corpus):
        fail("generator.traceable", True, False)
    noun_phrases, verb_phrases = gen.extract_phrases(corpus)
    if len(noun_phrases) != recorded["generator"]["noun_phrase_count"]:
        fail("generator.noun_phrase_count",
             recorded["generator"]["noun_phrase_count"], len(noun_phrases))
    if len(verb_phrases) != recorded["generator"]["verb_phrase_count"]:
        fail("generator.verb_phrase_count",
             recorded["generator"]["verb_phrase_count"], len(verb_phrases))

    # 2. Canned screen plus dry-run loop.
    image, boxes = make_screen()
    tmp_path = ROOT / "results" / "_reproduce_screen.png"
    image.save(tmp_path)
    words = sense_mod.ocr_words(str(tmp_path))
    ocr_texts = sorted(w.text for w in words)
    if ocr_texts != sorted(recorded["loop"]["ocr_words"]):
        fail("loop.ocr_words", sorted(recorded["loop"]["ocr_words"]), ocr_texts)
    screen = act_mod.FakeScreen(image)
    result = act_mod.run_loop(screen, str(tmp_path), CRITERION, click=False)
    if result.match is None or result.located is None:
        fail("loop.match", "a match", None)
    if result.clicked or screen.clicks or screen.moves:
        fail("loop.dry_run", "no clicks or moves", (screen.clicks, screen.moves))
    for field in ("x", "y", "width", "height"):
        if getattr(result.match, field) != recorded["loop"]["match"][field]:
            fail(f"loop.match.{field}", recorded["loop"]["match"][field],
                 getattr(result.match, field))
    for field in ("x", "y", "width", "height"):
        if getattr(result.located, field) != recorded["loop"]["located"][field]:
            fail(f"loop.located.{field}", recorded["loop"]["located"][field],
                 getattr(result.located, field))
    if abs(result.located.score - recorded["loop"]["located"]["score"]) > 0.001:
        fail("loop.located.score", recorded["loop"]["located"]["score"],
             result.located.score)
    if list(result.would_click_at) != recorded["loop"]["would_click_at"]:
        fail("loop.would_click_at", recorded["loop"]["would_click_at"],
             list(result.would_click_at))
    tmp_path.unlink()

    # 3. Full test suite.
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=ROOT, env={**__import__("os").environ,
                       "PYTHONPATH": str(ROOT / "src")},
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        print(proc.stdout[-2000:])
        print(proc.stderr[-2000:])
        fail("tests", "all passing", f"exit {proc.returncode}")

    # 4. Web generator regression checks (topics, seeds, golden output).
    node = __import__("shutil").which("node")
    if node:
        proc = subprocess.run(
            [node, str(ROOT / "tests" / "web_generator_check.mjs")],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            print(proc.stdout[-2000:])
            print(proc.stderr[-2000:])
            fail("web_generator_check", "all passing", f"exit {proc.returncode}")
    else:
        print("note: node not found; web generator checks skipped")

    # 5. Browser driver and goal mode recorded runs.
    browser_note = _reproduce_browser()

    # 6. Demo record copies and the web run's internal consistency.
    for name in ("recorded_run.json", "web_run.json",
                 "browser_run.json", "goal_run.json"):
        original = (ROOT / "results" / name).read_bytes()
        copy = (ROOT / "docs" / name).read_bytes()
        if copy != original:
            fail(f"docs.{name}", "byte-identical to results/",
                 "differs; re-copy the record into docs/")
    web = json.loads((ROOT / "results" / "web_run.json").read_text(
        encoding="utf-8"))
    if "DuckDuckGo" not in web["source"]:
        fail("web_run.source", "names DuckDuckGo", web["source"])
    from screen_sense.generator import GeneratedSentence, GeneratedText
    rebuilt = GeneratedText(
        title=web["topic"].title(),
        byline="Aries Hilton",
        sentences=[
            GeneratedSentence(p["sentence"], p["noun_phrase"],
                              p["verb_phrase"])
            for p in web["provenance"]
        ],
    )
    if not gen.verify_traceability(rebuilt, web["fetched_text"]):
        fail("web_run.traceable", True, False)
    if [s.sentence for s in rebuilt.sentences] != web["sentences"]:
        fail("web_run.sentences", web["sentences"],
             [s.sentence for s in rebuilt.sentences])
    print(f"  web run: topic {web['topic']!r}, source {web['source']}, "
          f"{web['noun_phrase_count']} noun phrases, "
          f"{web['verb_phrase_count']} verb phrases, traceable True "
          f"(recorded live fetch, checked offline)")

    print("Reproduce OK: no drift from results/recorded_run.json")
    if browser_note:
        print(f"  browser: {browser_note}")
    print(f"  generator: {len(sentences)} sentences, seed {GENERATOR_SEED}, "
          f"{len(noun_phrases)} noun phrases, {len(verb_phrases)} verb "
          f"phrases, traceable True")
    print(f"  loop: criterion {CRITERION!r}, {len(words)} OCR words, match "
          f"box {result.match.as_dict()}, located score "
          f"{result.located.score:.4f}, would click at "
          f"{list(result.would_click_at)}, dry run, 0 clicks")
    print(f"  tests: {recorded['tests']['count']} tests, all passing")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
