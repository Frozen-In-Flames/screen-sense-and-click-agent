# Screen Sense and Click Agent v1.1.0

The proposition release. Edition 158 (May 9, 2023) describes one system: from a single topic it sources its own inputs, generates language, sees a screen, and touches it. v1.0.0 shipped the parts as separate utilities and graded them by the level of the article's code samples. Those samples were produced with earlier AI tools, and their failures are in the samples, a degraded copy of the work, not in the method described. v1.1.0 builds the system as described: the whole loop, closed, plus a goal mode that runs it unsupervised and verifies its own results.

## What is new

* Goal mode (headline). Given goals, the agent runs the full chain unsupervised to completion: optional language step on a topic, goal parsing, order derivation, page sensing, locate, move, click through CDP, and verification of each outcome (the page received the click, and the goal's expected text is present in a fresh OCR read). A missed locate is retried up to a stated number of attempts; a click that lands but does not verify is recorded as a failure, never blindly retried. Every step, observation, and action is written to a run record. Dry run is the default; real clicks require `--execute`. Bounds: only the given goals, only the given page, no typing (so no credential entry), no purchase path.
* The goal graph. The same NLTK pipeline that generates sentences (tokenize, POS tag, the RegexpParser NP/VP grammar) parses each goal statement into noun phrases (the things) and verb phrases (the actions). Goals sharing a noun phrase connect; when the shared phrase is one goal's primary target and only context in another, the targeting goal runs first. The graph and the derived order are recorded in every goal run. Comprehension and generation are one mechanism, which is the article's design.
* Browser actuation. A browser driver mode (Playwright over CDP) opens a target page in a real Chromium, screenshots it, runs the same OCR and cross-correlation locate, and moves and clicks through the browser's own input pipeline (CDP mouse events, with the article's 0.5 second easeInOutQuad move). Sensing uses a full-page screenshot; the page is scrolled to bring the located point into view before the mouse moves.
* The demo runs the whole loop as one continuous run: topic in, generated sentences, the goal graph and its derived order computed live on the page, screen sensed, cursor travels, click lands on the target and the target confirms receipt.
* Three bundled corpora (space exploration, music production, gardening) in the Python tool and the web demo alike, selected by topic.

## Why

* The Generate fix exists because Aries Hilton reported it on the live demo on Nov 30, 2026: he set the topic to "Music Production", clicked Generate, and got space exploration sentences under a new title. Root cause: the web generator tokenized one hardcoded corpus; the topic only fed the title. The topic now selects the corpus in both the Python tool and the browser port, the page states which corpus was selected, and an unmatched topic falls back to the default with a visible note, never a silent swap. Regression checks prove two topics differ, two seeds differ, and the v1.0.0 space output is unchanged.
* Browser actuation exists because the point is correct: Python can move a mouse inside a web browser; VM automation does it and browser agents do it through CDP input dispatch, and the article described the loop in May 2023, before any of that was a product category. The build now does it rather than explaining why a page cannot.
* Goal mode exists because the strongest true version of the article's reach is not a negation. Where the article's framing reaches for consciousness, the copy cannot claim that; what it can ship is an unsupervised agent that completes a given task and verifies its own result, and that is what shipped. The v1.0.0 copy's flat negation ("does not claim consciousness, sentience, or agency") is replaced everywhere with the positive statement: an unsupervised goal-driven agent that completes the assigned task and verifies its own result; no consciousness is claimed, because none is needed for the claim being made.
* The attribution wording is corrected in the README, the demo page, and the v1.0.0 release notes: errors in the article's code samples are failures of the earlier AI tools that produced the samples, not of the article's author.

## Measured results

* Tests: 37/37 Python tests pass (18 from v1.0.0 plus topic selection, goal graph, browser driver, and goal mode tests), and all web generator regression checks pass (node).
* Goal mode recorded run (`results/goal_run.json`): topic "music production" generated 5 traceable sentences from the music corpus; two connected goals given in the wrong order ("click the save button in the settings panel" before "open the settings panel") were ordered [open, click] from the shared noun phrase "the settings panel"; both executed through CDP and both verified (“Save” present after the open click, “Saved” present after the save click). Overall success: true.
* Browser driver recorded run (`results/browser_run.json`): against the demo page served locally, the dry run located "Settings" at (350, 1352) with score 1.0000 and recorded zero page clicks; the click run clicked and the page itself recorded the click at viewport coordinates (382, 450).
* The v1.0.0 recorded run is unchanged: generator seed 7 values, canned-screen match box (62, 85, 130, 27), located score 1.0000, would click at (127, 98), dry run. `python scripts/reproduce.py` re-checks all of it, including the new browser and goal records.
* One performance fix with measured effect: Tesseract's OpenMP threads busy-wait under a CPU quota (49 s wall on the canned screen); capped at one thread the same OCR takes 1.6 s with identical output. The cap is set in `sense.py`.

## Honest limits

The demo page's in-page run uses the recorded sense and locate values (a static page carries no OCR engine) and moves a page cursor, not the visitor's physical mouse; both are labeled on the page. The Python browser driver and goal mode are the real actuation. Goal mode clicks located words only: it does not type, fill forms, or navigate beyond the given page. The browser tests skip with a stated reason only when no Chromium can launch in the environment; in this build's environment they ran.

## Post-release fix (same day)

The mandatory user-level verification caught one more defect before these notes were finalized: on the demo page, the browser tagger did not treat "open" and "click" as verbs, so the goal graph rendered the given (wrong) order while claiming to derive it. Fixed in commit `e4eb4aa` (the Python pipeline parsed both goals correctly all along). The verification observations: before the fix's Generate test, the default render showed the five v1.0.0 space sentences; after setting the topic to "Music Production" and clicking Generate, the sentences were music corpus sentences and the on-page note named the music corpus; the loop run ended with the click landing on "Settings" and the target confirming receipt, with the goal graph deriving "open the settings panel" before "click the save button in the settings panel".

## Licence

Apache-2.0.
