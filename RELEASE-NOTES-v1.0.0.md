# Screen Sense and Click Agent v1.0.0

First release. A desktop sense-and-act tool: it senses the screen with OCR, finds a word, and clicks it. It implements the eight-step see-and-click loop from the Astral Gateway article "Teaching AI To Sense" (edition 158, May 9, 2023), fixed where the article's code does not run as-is, plus the article's NLTK topic text generator with traceable phrase provenance.

## What is new

* Topic text generator: recombines noun phrases and verb phrases from a source text with NLTK, exactly the article's method. Every generated sentence is traceable: its noun phrase and verb phrase both occur in the source text, and the provenance is printed with the output.
* Screen sensor: OCR (Tesseract) reads the text on a screen image and finds a criterion word with its bounding box.
* Click agent: NumPy normalized cross-correlation locates the match on the screen, then moves the mouse and clicks with the article's parameters (0.5 second ease, left button, one click). Dry run is the default: locate and report, never click.
* A live demo page under docs/ showing the recorded run on a canned screen, plus a reproduce script that re-runs the generator, the loop, and the full test suite and fails loudly if any recorded value drifts.

## Why it was added

The article described a see-and-click loop and a phrase-recombination generator, but its code does not run as-is. This build makes both real and measurable: the fixes are listed in the README and module docstrings, and every headline number comes from a recorded run that the reproduce script re-checks end to end.

## Measured results

Recorded run, reproduced from a clean checkout by `python scripts/reproduce.py`:

* Generator: topic "space exploration", 5 sentences, seed 7, bundled local corpus: 77 noun phrases, 20 verb phrases, all five sentences traceable to source phrases.
* Canned-screen loop: OCR reads 6 words on the canned screen; the eight-step loop in dry-run mode on the criterion "Settings" finds the match box (62, 85, 130, 27) with located score 1.0000, would click at (127, 98), and performs 0 clicks and 0 moves, as a dry run must.
* Tests: 18/18 pass.

## Honest limits

It does not use the Bing Search API or any paid API and never asks for an API key; the default text source is a bundled local corpus, and `--web` uses a key-free DuckDuckGo HTML search with local-corpus fallback. It does not search the live web for images; the vision half works on a screenshot or a supplied image file. It does not run unsupervised against a live desktop: dry run is the default. It does not claim consciousness, sentience, or agency; it executes one instructed locate-and-click, and the copy says exactly that.

## Licence

Apache-2.0.
