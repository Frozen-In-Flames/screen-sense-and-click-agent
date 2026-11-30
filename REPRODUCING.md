# Reproducing the recorded run

One command reproduces everything in `results/recorded_run.json` from a
clean checkout:

```sh
python scripts/reproduce.py
```

It re-runs three things and compares each value against the recorded
run, exiting nonzero and naming the differing field on any drift:

1. The topic text generator: topic "space exploration", 5 sentences,
   seed 7, local corpus. Expected: 77 noun phrases, 20 verb phrases,
   traceable, and the five recorded sentences.
2. The canned-screen loop: rebuilds `docs/canned_screen.png`, runs OCR
   (expected 6 words), runs the eight-step loop in dry-run mode on
   criterion "Settings" (expected match box (62, 85, 130, 27),
   located score 1.0000, would click at (127, 98), 0 clicks, 0 moves).
3. The full test suite: 18 tests, all passing.

Prerequisites: the install steps in the README (Python dependencies,
Tesseract binary, NLTK data). The reproduce script uses the repo's
`.venv` Python when run as `.venv/bin/python scripts/reproduce.py`.
