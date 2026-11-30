# Screen Sense and Click Agent v1.0.0

First release. A desktop sense-and-act tool: it senses the screen with OCR, finds a word, and clicks it. It implements the eight-step see-and-click loop from the Astral Gateway article "Teaching AI To Sense" (edition 158, May 9, 2023), plus the article's NLTK topic text generator with traceable phrase provenance. The article's code samples, produced with earlier AI tools, do not run as-is; the failures are in those samples, and this build fixes them.

## What is new

* Topic text generator: recombines noun phrases and verb phrases from a source text with NLTK, exactly the article's method. Every generated sentence is traceable: its noun phrase and verb phrase both occur in the source text, and the provenance is printed with the output.
* Screen sensor: OCR (Tesseract) reads the text on a screen image and finds a criterion word with its bounding box.
* Click agent: NumPy normalized cross-correlation locates the match on the screen, then moves the mouse and clicks with the article's parameters (0.5 second ease, left button, one click). Dry run is the default: locate and report, never click.
* A live demo page under docs/ showing the recorded run on a canned screen, plus a reproduce script that re-runs the generator, the loop, and the full test suite and fails loudly if any recorded value drifts.

## Why it was added

The article described a see-and-click loop and a phrase-recombination generator. Its code samples, produced with earlier AI tools, do not run as-is; the failures are in those samples, a degraded copy of the work, not in the method described. This build makes the method real and measurable: the fixes are listed in the README and module docstrings, and every headline number comes from a recorded run that the reproduce script re-checks end to end.

## Measured results

Recorded run, reproduced from a clean checkout by `python scripts/reproduce.py`:

* Generator: topic "space exploration", 5 sentences, seed 7, bundled local corpus: 77 noun phrases, 20 verb phrases, all five sentences traceable to source phrases.
* Canned-screen loop: OCR reads 6 words on the canned screen; the eight-step loop in dry-run mode on the criterion "Settings" finds the match box (62, 85, 130, 27) with located score 1.0000, would click at (127, 98), and performs 0 clicks and 0 moves, as a dry run must.
* Tests: 18/18 pass.

## Honest limits

It does not use the Bing Search API or any paid API and never asks for an API key; the default text source is a bundled local corpus, and `--web` uses a key-free DuckDuckGo HTML search with local-corpus fallback. It does not search the live web for images; the vision half works on a screenshot or a supplied image file. It does not run unsupervised against a live desktop: dry run is the default. What it is, stated positively: a sense-and-act tool that finds a word on a screen and reports exactly where it would click, clicking only under an explicit flag with a target region. No consciousness is claimed, because none is needed for the claim being made.

## Licence

Apache-2.0.

*Copy corrected Nov 30, 2026: the original notes framed the failures in the article's code samples as the article's own. The samples were produced with earlier AI tools; the failures are theirs, and the wording above now attributes them correctly. No measured results changed.*
