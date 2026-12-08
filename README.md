# Screen Sense and Click Agent

One system, as described in Aries Hilton's Astral Gateway article
"Teaching AI To Sense" (edition 158, May 9, 2023): from a single topic
it sources its own inputs, generates language about the topic, sees a
screen, and touches it, ending in a real mouse move and click. Sense,
language, and actuation closed in one self-sourcing loop, assembled
from free off-the-shelf Python libraries, in May 2023, before
"computer use" existed as a product category. One agent that reads,
writes, sees, and touches.

The article's code samples were produced with earlier AI tools, and
the samples as published do not run as-is. The failures are in those
samples, a degraded copy of the work, not in the method the article
describes; this build fixes them and reconstructs the method
faithfully.

Live demo:
https://frozen-in-flames.github.io/screen-sense-and-click-agent/
The demo is the application's interactive surface plus its recorded
runs: the generator and the whole-loop run are live on the page, and
every mode of the tool is shown with its actual command and its
recorded output, rendered from the run records in `results/`.

## What it is

* A topic text generator that recombines noun phrases and verb phrases
  from a source text with NLTK, exactly the article's method. Every
  generated sentence is traceable: its noun phrase and verb phrase both
  occur in the source text. Sourcing is self-sourcing, the article's
  design: a bundled topic (space exploration, music production,
  gardening) generates from its bundled corpus, and any other topic
  automatically fetches its source text from DuckDuckGo (key-free:
  HTML search, then the Instant Answer API). Every output names its
  source; the bundled default corpus is the last resort, used only
  when the fetch fails, with the fallback stated.
* A screen sensor: OCR (Tesseract) reads the text on a screen image and
  finds a criterion word with its bounding box.
* A click agent: NumPy normalized cross-correlation locates the match
  on the screen, then moves the mouse and clicks with the article's
  parameters (0.5 second ease, left button, one click).
* A browser driver: the same loop inside a real Chromium (Playwright
  over CDP). It screenshots the page, runs the same OCR and locator,
  and moves and clicks through the browser's own input pipeline (CDP
  mouse events, the channel VM and browser automation uses).
* Goal mode: given goals, the agent runs the whole chain unsupervised
  to completion and verifies its own result. The same NLTK phrase
  pipeline that generates sentences parses each goal into noun phrases
  (the things) and verb phrases (the actions); goals that share a noun
  phrase connect in a goal graph, and the agent derives the execution
  order from the graph, so a goal that opens what another goal needs
  runs first even when listed second. Comprehension and generation are
  one mechanism, which is the article's design.

## What it is not

* It is not the article's code samples ported verbatim. The samples,
  produced with earlier AI tools, do not run as-is; the fixes are
  listed below and in the module docstrings.
* It does not use the Bing Search API or any paid API, and it never
  asks for an API key. Web sourcing is DuckDuckGo, key-free; `--web`
  forces it for any topic, and it engages automatically for any topic
  without a bundled corpus.
* The vision half works on screens it is given: a desktop screenshot,
  a browser page, or a supplied image file.
* What it is, stated positively: an unsupervised goal-driven agent
  that completes the assigned task and verifies its own result. No
  consciousness is claimed, because none is needed for the claim being
  made.
* Dry run is the default everywhere: locate and report, never click
  without the explicit click flag and region. A live-desktop
  unsupervised run is recorded (see the claims section): the agent
  screenshotted a live X desktop, OCR-located its target, clicked
  it with a real mouse event, and verified the result, with no
  human in the loop. Goal mode acts only inside its given goals
  and page, never types (so it cannot enter credentials), and has
  no purchase path.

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
phrase as JSON. A topic with no bundled corpus fetches its source
text from DuckDuckGo automatically; add `--web` to force DuckDuckGo
sourcing for a bundled topic too.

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

Run the loop inside a real browser instead (Playwright over CDP;
`playwright` is in requirements.txt, and a Chromium binary must be
installed, via `playwright install chromium` or an existing
Playwright browser cache):

```sh
PYTHONPATH=src python -m screen_sense browse \
  --url https://example.com --find Settings
```

Dry run by default; `--click` with `--region X,Y,W,H` (page
coordinates) clicks for real through CDP mouse events.

Goal mode: parse goals, derive their order, run the chain
unsupervised, verify each outcome. Goals are given as statements;
`--expect` (repeatable, in goal order) names text that must be on the
page after that goal's click. `--topic` runs the language step first.
Dry run unless `--execute` is passed:

```sh
PYTHONPATH=src python -m screen_sense goal \
  --url http://localhost:8000/tests/goal_test_page.html \
  --goal "click the save button in the settings panel" --expect Saved \
  --goal "open the settings panel" --expect Save \
  --topic "music production" --execute
```

Those two goals are listed in the wrong order on purpose: the goal
graph derives "open the settings panel" first from the shared noun
phrase. The recorded run is in `results/goal_run.json`.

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

## Where the published samples fail, and the fixes

The article's code samples were produced with earlier AI tools; the
failures below are in those samples, not in the method described.

* The samples' verb-phrase grammar ends `+$`, which anchors the
  phrase to the end of the sentence's tag string. It returns zero verb
  phrases on ordinary prose (verified). The shipped grammar drops the
  `$`: `VP: {<VB.*><NP|PP|CLAUSE>+}`.
* The samples' `generate_text` calls `requests.get` without importing
  `requests`. This build imports what it uses.
* The samples pass raw downloaded bytes to `Image.open`, which needs
  a file path or a stream. This build loads from a path.
* The samples set `best_match` to an image URL string and pass it to
  `locateOnScreen`, which needs a local image file. Here the match is a
  word with a bounding box, and the template is a crop of that box.
* The samples describe `pytesseract.image_to_string` as "defined
  earlier" but never define it. This build uses pytesseract plus
  `image_to_data` so every match carries its bounding box.
* The samples' "space exploration" sample output is pasted factual
  prose, not output of the NP plus VP recombination. This build's
  outputs are recombined fragments, and the README says so. The sample
  run below is real output of the shipped tool.
* The samples fetch source text from the Bing Search API with a
  subscription key. This build never uses Bing.

## Verification

50 tests, all passing
(`PYTHONPATH=src python -m unittest discover -s tests`), plus the web
generator regression checks (`node tests/web_generator_check.mjs`).
The checks include negative controls:

* Generator traceability: for seeds 1 to 5, every output sentence's
  noun phrase and verb phrase occur in the source text. The space
  corpus yields 77 noun phrases and 20 verb phrases. Traceability is
  checked on word sequences, so phrases match across the punctuation
  of real web prose (v1.1.1).
* Topic selection (the v1.1.0 fix): each bundled topic generates from
  its own corpus; music sentences differ from space sentences at the
  same seed. On the web demo, two topics produce different sentence
  sets, two seeds on one topic produce different selections, and the
  v1.0.0 recorded space output (seed 7 and 8) is byte-identical after
  the fix (tests/golden_web_v100.json).
* Web sourcing (the v1.1.1 fix): an unmatched topic fetches its source
  text from DuckDuckGo automatically, in the Python tool and on the
  demo page; the fetch routes are tested with the fetch mocked, the
  Instant Answer parsing is tested against a real recorded API
  response, and a recorded live run for "jazz drumming"
  (`results/web_run.json`) proves web-sourced generation with every
  sentence traceable to the fetched text. The bundled default corpus
  is reached only when the fetch fails, and the fallback is stated.
* Tiled OCR (v1.1.1): images taller than 1600 px are read in
  overlapping tiles with boxes in full-image coordinates (110 s to
  58 s measured on the demo page screenshot); short images take the
  single-pass path, unchanged.
* Page settle (v1.1.1): the browser driver waits for network idle
  and a stable layout before sensing; without it, the same word's
  OCR box landed 1 px apart on successive runs of the demo page.
  The reproduce check compares the browser record's located box
  with a 2 px tolerance for that measured variance; the score
  tolerance stays 0.001 and the canned-screen comparison stays
  exact.
* OCR check: the synthetic screen image's seeded text is found with
  its bounding box. Recorded run: 6 words read, "Settings" found at
  box (62, 85, 130, 27) with confidence 96.0.
* Absent-criterion check: a word not on the screen yields no match, no
  click, and exit code 2.
* Dry-run check: without `--click`, the click path is never called
  (asserted against the fake screen: 0 moves, 0 clicks). The browser
  driver dry run likewise records zero page clicks, and goal mode in
  dry run performs no act step.
* Decoy check: the template matcher does not match a different image,
  and a template from one screen does not match another.
* Click safety: a click without `--region`, or with the point outside
  the region, is refused.
* Goal graph: two connected goals given in the wrong order are
  reordered from their shared noun phrase; unrelated goals produce no
  edges and keep their given order (negative control).
* Goal mode, executed: on the goal test page, both connected goals
  complete in the derived order and both outcomes verify from a fresh
  OCR read (the panel's "Save" appears after the open click; "Saved"
  appears after the save click). Recorded in `results/goal_run.json`.
* Browser driver, executed: the click run against the demo page is
  received by the page itself (one recorded page click). Recorded in
  `results/browser_run.json`: dry run located "Settings" at
  (722, 3649), score 1.0000, on the demo page as served locally; the
  click run's click was received by the page at viewport (752, 450).

`python scripts/reproduce.py` re-runs the generator, the canned-screen
loop, the test suite, the web generator checks, the browser and goal
records, and the web run's internal consistency, and fails loudly on
any drift. See `REPRODUCING.md`.

## Claims, implications, methods, proofs

Documented the way the patent office does; the demo page carries this
section in full.

* Claim (goal level): the agent closes sense, language, and actuation
  in one self-sourcing loop (May 9, 2023). Implication (the UVP):
  given a topic, it writes its own source text; given a goal set, it
  orders, executes, and verifies the goals itself. Methods: NLTK
  phrase recombination with traceability, DuckDuckGo self-sourcing,
  OCR + NCC locate, CDP input, NLTK goal graph, fresh-read
  verification. Proofs: the recorded runs in `results/`, the test
  suite, the negative controls.
* Claim as stated in the article's framing: the computer is
  conscious. Claim as implemented: unsupervised goal-driven operation
  (goal mode), construed by function, not taken literally and not
  dismissed. Method: goal mode. Proof: `results/goal_run.json`.
* Claim: the agent operates a live desktop unsupervised, with no
  human in the loop. Status: PROVEN, recorded in
  `results/live_desktop_run.json` (Dec 8, 2026). The agent ran
  against a live X desktop (Xvfb, 1280x800), screenshotted it
  through the shipped PyAutoGUI backend, OCR-matched its target
  ("Settings", score 1.0000), moved and clicked with a real mouse
  event inside the permitted region, and the target application
  responded (its click marker fired; a follow-up sense pass
  matched the changed label "Opened"). Scope, stated plainly: the
  desktop was a virtual framebuffer X server and the target a
  local test window; no physical-machine desktop run is claimed.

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

Dry run is the default everywhere. A real click needs an explicit
flag (`--click` with a `--region` on the desktop and browser paths,
`--execute` in goal mode), and the click point must fall inside the
region or the page. The tool never runs unsupervised against a live
desktop: run it with a screen you can see, on a criterion you chose,
and watch what it does. Goal mode is the one unsupervised mode, and it
is bounded: only the given goals, only the given page, no typing, no
purchases, and every outcome verified and recorded.

## Attribution

Built from "Teaching AI To Sense", Astral Gateway edition 158,
May 9, 2023, by Aries Hilton. The article credits "Aries Hilton and
Zara Bing"; this build attributes its generated text to Aries Hilton
only. "Zara Bing" appears here solely as that source attribution.

## License

Apache License 2.0. See `LICENSE`.
