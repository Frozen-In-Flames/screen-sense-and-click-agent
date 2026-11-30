"""Tests for the NLTK topic text generator, including traceability."""

import unittest

from screen_sense.generator import (
    extract_phrases,
    generate_sentence,
    generate_text,
    load_corpus,
    verify_traceability,
)

CORPUS = load_corpus()


class TestGenerator(unittest.TestCase):
    def test_extract_phrases_finds_both_kinds(self):
        noun_phrases, verb_phrases = extract_phrases(CORPUS)
        self.assertGreater(len(noun_phrases), 10)
        self.assertGreater(len(verb_phrases), 5)

    def test_traceability_across_seeds(self):
        """Every output sentence's NP and VP occur in the source text."""
        for seed in range(1, 6):
            generated = generate_text(
                "space exploration", CORPUS, count=5, seed=seed
            )
            self.assertEqual(len(generated.sentences), 5)
            for sentence in generated.sentences:
                self.assertIn(sentence.noun_phrase.lower(), CORPUS.lower())
                self.assertIn(sentence.verb_phrase.lower(), CORPUS.lower())
            self.assertTrue(verify_traceability(generated, CORPUS))

    def test_deterministic_with_seed(self):
        first = generate_text("space exploration", CORPUS, count=5, seed=7)
        second = generate_text("space exploration", CORPUS, count=5, seed=7)
        self.assertEqual(
            [s.sentence for s in first.sentences],
            [s.sentence for s in second.sentences],
        )

    def test_different_seeds_differ(self):
        first = generate_text("space exploration", CORPUS, count=5, seed=7)
        second = generate_text("space exploration", CORPUS, count=5, seed=8)
        self.assertNotEqual(
            [s.sentence for s in first.sentences],
            [s.sentence for s in second.sentences],
        )

    def test_count_clamped_to_article_range(self):
        self.assertEqual(
            len(generate_text("space exploration", CORPUS, count=1).sentences),
            3,
        )
        self.assertEqual(
            len(generate_text("space exploration", CORPUS, count=99).sentences),
            10,
        )

    def test_sentence_is_recombination_not_source_sentence(self):
        """Output sentences are NP plus VP recombinations, not copied lines."""
        generated = generate_text("space exploration", CORPUS, count=5, seed=7)
        source_sentences = [s.strip() for s in CORPUS.split(".") if s.strip()]
        for sentence in generated.sentences:
            self.assertTrue(sentence.sentence.endswith("."))
            self.assertNotIn(sentence.sentence[:-1], source_sentences)

    def test_empty_source_raises(self):
        import random

        with self.assertRaises(ValueError):
            generate_sentence("", random.Random(1))

    def test_title_and_byline(self):
        generated = generate_text("space exploration", CORPUS, count=3, seed=1)
        self.assertEqual(generated.title, "Space Exploration")
        self.assertEqual(generated.byline, "Aries Hilton")


if __name__ == "__main__":
    unittest.main()
