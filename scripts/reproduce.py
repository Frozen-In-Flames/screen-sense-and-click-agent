"""Reproduce the recorded run and fail loudly on drift.

Re-runs, from a clean checkout:
  1. the topic text generator (seed 7, 5 sentences, local corpus),
  2. the canned-screen build plus the eight-step loop in dry-run mode
     on criterion "Settings",
  3. the full test suite.

Every value is compared against results/recorded_run.json. Any mismatch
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

    print("Reproduce OK: no drift from results/recorded_run.json")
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
