"""Screen Sense and Click Agent.

A desktop sense-and-act tool built from the eight-step see-and-click loop
in Aries Hilton's Astral Gateway article "Teaching AI To Sense"
(edition 158, May 9, 2023). The tool senses the screen with OCR, finds a
word, and clicks it. Dry run is the default: locate and report, never click.

Modules:
  generator: NLTK phrase-recombination topic text generator.
  sense:     OCR reading of a screen image plus criterion search.
  act:       Screen backends (real PyAutoGUI, fake for tests), NumPy
             template matching, and the eight-step loop.
  cli:       command line entry point.
"""
