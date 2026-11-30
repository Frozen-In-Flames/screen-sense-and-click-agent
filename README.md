# Screen Sense and Click Agent

A desktop sense-and-act tool: it senses the screen with OCR, finds a
word, and clicks it. It implements the eight-step see-and-click loop
from Aries Hilton's Astral Gateway article "Teaching AI To Sense"
(edition 158, May 9, 2023), fixed where the article's code does not run
as-is, plus the article's NLTK topic text generator with traceable
phrase provenance.

Live demo:
https://frozen-in-flames.github.io/screen-sense-and-click-agent/

## What it is

* A topic text generator that recombines noun phrases and verb phrases
  from a source text with NLTK, exactly the article's method. Every
  generated sentence is traceable: its noun phrase and verb phrase both
  occur in the source text.
* A screen sensor: OCR (Tesseract) reads the text on a screen image and
  finds a criterion word with its bounding box.
* A click agent: NumPy normalized cross-correlation locates the match
  on the screen, then moves the mouse and clicks with the article's
  parameters (0.5 second ease, left button, one click).

## What it is not

* It is not the article's code ported verbatim. The article's code does
  not run as-is; the fixes are listed below and in the module
  docstrings.
* It does not use the Bing Search API or any paid API, and it never
  asks for an API key. The default text source is a bundled local
  corpus; `--web` uses a key-free DuckDuckGo HTML search with
  local-corpus fallback.
* It does not search the live web for images. The vision half works on
  a screenshot or a supplied image file.
* It does not claim consciousness, sentience, or agency. It executes
  one instructed locate-and-click, and the copy says exactly that.
* It does not run unsupervised against a live desktop. Dry run is the
  default: locate and report, never click.

## Install

Python 3.10 or newer, plus the Tesseract binary (`tesseract-ocr` on
Debian/Ubuntu, `tesseract` on macOS with Homebrew).

```sh
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -c "import nltk; nltk.download('punkt'); \
  nltk.download('punkt_tab'); \
  nltk.download('averaged_perceptron_tagger_eng'); \
  nltk.download('maxent_ne_chunker_tab'); nltk.download('words')"
```

## Usage

Generate topic text (deterministic with `--seed`):

```sh
PYTHONPATH=src python -m screen_sense generate \
  --topic "space exploration" --sentences 5 --seed 7
```

Add `--provenance` to print each sentence's noun phrase and verb
phrase as JSON. Add `--web` to fetch the source text from a DuckDuckGo
search instead of the bundled corpus.

Sense a screen image (exit 0 when the word is found, 2 when not):

```sh
PYTHONPATH=src python -m screen_sense sense \
  --image docs/canned_screen.png --find Settings
```

Run the eight-step loop in dry-run mode (locate and report, no click):

```sh
PYTHONPATH=src python -m screen_sense act \
  --image docs/canned_screen.png --find Settings
```

Click for real: pass `--click` with a `--region X,Y,W,H`. The click
point must fall inside the region or the click is refused. `--live`
captures the real screen with PyAutoGUI instead of reading a file.

```sh
PYTHONPATH=src python -m screen_sense act --live --find Settings \
  --click --region 0,0,800,400
```

## The eight-step loop

1. Image search: skipped for a local screen image (no Bing image search).
2. Download: skipped for a local screen image.
3. Load the image with Pillow.
4. OCR it with Tesseract through pytesseract.
5. Compare the text with the criterion and take the best match
   (highest OCR confidence).
6. Locate the match on the screen by NumPy normalized
   cross-correlation, threshold 0.9 (the article's confidence).
7. Move the mouse (0.5 seconds, easeInOutQuad).
8. Click (left button, one click).

Steps 7 and 8 run only with `--click` and a `--region`; otherwise the
loop reports where it would have moved and clicked.

## Fixes to the article's code

* The article's verb-phrase grammar ends `+$`, which anchors the
  phrase to the end of the sentence's tag string. It returns zero verb
  phrases on ordinary prose (verified). The shipped grammar drops the
  `$`: `VP: {<VB.*><NP|PP|CLAUSE>+}`.
* The article's `generate_text` calls `requests.get` without importing
  `requests`. This build imports what it uses.
* The article passes raw downloaded bytes to `Image.open`, which needs
  a file path or a stream. This build loads from a path.
* The article sets `best_match` to an image URL string and passes it to
  `locateOnScreen`, which needs a local image file. Here the match is a
  word with a bounding box, and the template is a crop of that box.
* The article describes `pytesseract.image_to_string` as "defined
  earlier" but never defines it. This build uses pytesseract plus
  `image_to_data` so every match carries its bounding box.
* The article's "space exploration" sample output is pasted factual
  prose, not output of the NP plus VP recombination. This build's
  outputs are recombined fragments, and the README says so. The sample
  run below is real output of the shipped tool.
* The article fetches source text from the Bing Search API with a
  subscription key. This build never uses Bing.

## Verification

18 tests, all passing
(`PYTHONPATH=src python -m unittest discover -s tests`). The checks
include negative controls:

* Generator traceability: for seeds 1 to 5, every output sentence's
  noun phrase and verb phrase occur in the source text. The corpus
  yields 77 noun phrases and 20 verb phrases.
* OCR check: the synthetic screen image's seeded text is found with
  its bounding box. Recorded run: 6 words read, "Settings" found at
  box (62, 85, 130, 27) with confidence 96.0.
* Absent-criterion check: a word not on the screen yields no match, no
  click, and exit code 2.
* Dry-run check: without `--click`, the click path is never called
  (asserted against the fake screen: 0 moves, 0 clicks).
* Decoy check: the template matcher does not match a different image,
  and a template from one screen does not match another.
* Click safety: a click without `--region`, or with the point outside
  the region, is refused.

`python scripts/reproduce.py` re-runs the generator, the canned-screen
loop, and the test suite, and fails loudly on any drift from
`results/recorded_run.json`. See `REPRODUCING.md`.

Recorded run (seed 7, 5 sentences, criterion "Settings"):

```text
Mission planners copy the silence.
radio signals study the planets.
orbit keeps a record.
Engineers take minutes.
lunar soil study the planets.
```

Located at (62, 85), score 1.0000 at threshold 0.9. Would move to
(127, 98) and click. Dry run: 0 clicks.

## Safety

Dry run is the default. A real click needs an explicit `--click` flag
with a `--region`, and the click point must fall inside that region.
The tool never runs unsupervised against a live desktop: run it with a
screen you can see, on a criterion you chose, and watch what it does.

## Attribution

Built from "Teaching AI To Sense", Astral Gateway edition 158,
May 9, 2023, by Aries Hilton. The article credits "Aries Hilton and
Zara Bing"; this build attributes its generated text to Aries Hilton
only. "Zara Bing" appears here solely as that source attribution.

## License

Apache License 2.0. See `LICENSE`.
