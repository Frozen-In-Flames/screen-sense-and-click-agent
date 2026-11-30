"""Tests for topic-based corpus selection (the v1.1.0 Generate fix).

v1.0.0 always generated from the space exploration corpus whatever
topic was requested, in the Python tool as well as on the web demo
(the defect Aries Hilton reported on the live demo, Nov 30, 2026).
These tests pin the fix: a topic selects its bundled corpus, an
unmatched topic falls back to the default with the fallback stated,
and the v1.0.0 recorded space exploration run is untouched.
"""

import unittest

from screen_sense.generator import (
    corpus_for_topic,
    generate_text,
    load_corpus,
    source_text_for_topic,
    verify_traceability,
)


class TestCorpusForTopic(unittest.TestCase):
    def test_music_topic_selects_music_corpus(self):
        path, canonical, matched = corpus_for_topic("Music Production")
        self.assertTrue(matched)
        self.assertEqual(canonical, "music production")
        self.assertEqual(path.name, "music_production.txt")

    def test_gardening_topic_and_aliases(self):
        for topic in ("gardening", "Garden", "vegetable gardening"):
            path, canonical, matched = corpus_for_topic(topic)
            self.assertTrue(matched, topic)
            self.assertEqual(canonical, "gardening")
            self.assertEqual(path.name, "gardening.txt")

    def test_space_topic_selects_space_corpus(self):
        path, canonical, matched = corpus_for_topic("space exploration")
        self.assertTrue(matched)
        self.assertEqual(path.name, "space_exploration.txt")

    def test_unmatched_topic_falls_back_explicitly(self):
        path, canonical, matched = corpus_for_topic("underwater basket weaving")
        self.assertFalse(matched)
        self.assertEqual(canonical, "space exploration")
        self.assertEqual(path.name, "space_exploration.txt")
        _, kind = source_text_for_topic("underwater basket weaving", use_web=False)
        self.assertIn("fallback", kind)

    def test_source_kind_names_selected_corpus(self):
        _, kind = source_text_for_topic("music production", use_web=False)
        self.assertIn("music_production.txt", kind)


class TestTopicGeneration(unittest.TestCase):
    def test_topics_generate_from_their_own_corpus(self):
        for topic in ("music production", "gardening", "space exploration"):
            text, _ = source_text_for_topic(topic, use_web=False)
            generated = generate_text(topic, text, count=5, seed=7)
            self.assertTrue(verify_traceability(generated, text), topic)

    def test_music_sentences_differ_from_space(self):
        music_text, _ = source_text_for_topic("music production", use_web=False)
        space_text, _ = source_text_for_topic("space exploration", use_web=False)
        music = generate_text("music production", music_text, count=5, seed=7)
        space = generate_text("space exploration", space_text, count=5, seed=7)
        self.assertNotEqual(
            [s.sentence for s in music.sentences],
            [s.sentence for s in space.sentences],
        )

    def test_bundled_corpora_are_distinct_texts(self):
        texts = {
            load_corpus(corpus_for_topic(t)[0])
            for t in ("music production", "gardening", "space exploration")
        }
        self.assertEqual(len(texts), 3)


if __name__ == "__main__":
    unittest.main()
