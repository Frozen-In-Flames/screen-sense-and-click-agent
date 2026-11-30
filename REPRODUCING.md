# Reproducing the recorded runs

One command reproduces everything in `results/` from a clean
checkout:

```sh
python scripts/reproduce.py
```

It re-runs five things and compares each value against the recorded
runs, exiting nonzero and naming the differing field on any drift:

1. The topic text generator: topic "space exploration", 5 sentences,
   seed 7, local corpus. Expected: 77 noun phrases, 20 verb phrases,
   traceable, and the five recorded sentences.
2. The canned-screen loop: rebuilds `docs/canned_screen.png`, runs OCR
   (expected 6 words), runs the eight-step loop in dry-run mode on
   criterion "Settings" (expected match box (62, 85, 130, 27),
   located score 1.0000, would click at (127, 98), 0 clicks, 0 moves).
3. The full test suite: 37 tests, all passing.
4. The web generator regression checks (node,
   `tests/web_generator_check.mjs`): two topics produce different
   sentence sets, two seeds on one topic produce different selections,
   an unmatched topic falls back with the fallback reported, each
   embedded corpus matches its `corpus/*.txt` file, and the v1.0.0
   golden output for the space exploration corpus (seed 7 and 8,
   64 noun phrases, 29 verb phrases) is unchanged.
5. The browser records: the driver dry run against the demo page
   served locally (compared with `results/browser_run.json`), and the
   goal mode run against `tests/goal_test_page.html` (compared with
   `results/goal_run.json`: derived order, success, both
   verifications). Skipped with a printed note when no Chromium can
   launch in the environment.

To re-record the browser and goal runs themselves:

```sh
python scripts/record_browser_run.py
```

Prerequisites: the install steps in the README (Python dependencies,
Tesseract binary, NLTK data), plus node for step 4 and a Chromium
binary Playwright can drive for step 5 (`playwright install chromium`
or an existing Playwright browser cache). The reproduce script uses
the repo's `.venv` Python when run as
`.venv/bin/python scripts/reproduce.py`.
