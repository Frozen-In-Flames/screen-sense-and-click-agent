"""Tests for self-sourcing: DuckDuckGo as the automatic source.

The article's ``generate_text(topic)`` searched the web for texts on
the topic and generated from what it found; self-sourcing is the
design. v1.1.0 replaced an unmatched topic's web search with a silent
bundled-corpus fallback (the defect Aries Hilton reported on the live
demo, Nov 30, 2026: "Why is it still falling back to default when
corpus is empty instead of grabbing the context from duck duck go?").
v1.1.1 restores the design: an unmatched topic fetches DuckDuckGo
automatically, the source kind names the route that supplied the
text, and the bundled default is the last resort, stated.

Network access is mocked throughout; the live fetch is recorded in
results/web_run.json. The Instant Answer parsing test runs against a
real recorded API response (tests/ddg_ia_jazz.json, fetched from
api.duckduckgo.com for "jazz drumming" on Nov 30, 2026).
"""

import io
import json
import unittest
from pathlib import Path
from unittest import mock

from screen_sense import generator as gen

FIXTURE = Path(__file__).parent / "ddg_ia_jazz.json"

WEB_TEXT = (
    "Jazz drumming drives the band with brushes, ride patterns, and "
    "syncopated accents. Drummers study the great soloists and practice "
    "rudiments every day. The ride cymbal keeps time while the snare "
    "answers the horns. Every young drummer learns the swing pattern "
    "before anything else."
)


def _raise(route):
    return mock.Mock(side_effect=RuntimeError(f"{route} unavailable"))


class TestAutomaticSourcing(unittest.TestCase):
    def test_unmatched_topic_fetches_duckduckgo_automatically(self):
        with mock.patch.object(
            gen, "fetch_web_source", return_value=(WEB_TEXT, "DuckDuckGo HTML search (html.duckduckgo.com)")
        ) as fetch:
            text, kind = gen.source_text_for_topic("jazz drumming")
        fetch.assert_called_once()
        self.assertEqual(text, WEB_TEXT)
        self.assertIn("DuckDuckGo", kind)

    def test_unmatched_topic_web_failure_falls_back_and_says_so(self):
        with mock.patch.object(gen, "fetch_web_source", _raise("web")):
            text, kind = gen.source_text_for_topic("jazz drumming")
        self.assertIn("fallback", kind)
        self.assertIn("DuckDuckGo fetch", kind)
        self.assertIn("space_exploration.txt", kind)
        self.assertGreater(len(text), 100)

    def test_matched_topic_uses_bundled_corpus_without_fetching(self):
        with mock.patch.object(gen, "fetch_web_source", _raise("web")) as fetch:
            text, kind = gen.source_text_for_topic("music production")
        fetch.assert_not_called()
        self.assertIn("music_production.txt", kind)

    def test_forced_web_applies_to_matched_topics(self):
        with mock.patch.object(
            gen, "fetch_web_source", return_value=(WEB_TEXT, "DuckDuckGo HTML search (html.duckduckgo.com)")
        ) as fetch:
            text, kind = gen.source_text_for_topic("music production", use_web=True)
        fetch.assert_called_once()
        self.assertEqual(text, WEB_TEXT)
        self.assertIn("DuckDuckGo", kind)

    def test_offline_mode_never_fetches(self):
        with mock.patch.object(gen, "fetch_web_source", _raise("web")) as fetch:
            _, kind = gen.source_text_for_topic("jazz drumming", use_web=False)
        fetch.assert_not_called()
        self.assertIn("fallback", kind)

    def test_generation_from_web_text_is_traceable(self):
        with mock.patch.object(
            gen, "fetch_web_source", return_value=(WEB_TEXT, "DuckDuckGo HTML search (html.duckduckgo.com)")
        ):
            text, _ = gen.source_text_for_topic("jazz drumming")
        generated = gen.generate_text("jazz drumming", text, count=5, seed=7)
        self.assertTrue(gen.verify_traceability(generated, text))


class TestFetchRoutes(unittest.TestCase):
    def test_html_route_short_circuits(self):
        with mock.patch.object(
            gen, "fetch_duckduckgo_html", return_value=WEB_TEXT
        ) as html, mock.patch.object(
            gen, "fetch_duckduckgo_instant", _raise("instant")
        ) as instant:
            text, route = gen.fetch_web_source("jazz drumming")
        self.assertEqual(text, WEB_TEXT)
        self.assertIn("HTML search", route)
        instant.assert_not_called()

    def test_instant_answer_route_when_html_returns_nothing(self):
        with mock.patch.object(
            gen, "fetch_duckduckgo_html", _raise("html")
        ), mock.patch.object(
            gen, "fetch_duckduckgo_instant",
            return_value=(WEB_TEXT, "abstract source Wikipedia (https://example.org)"),
        ):
            text, route = gen.fetch_web_source("jazz drumming")
        self.assertEqual(text, WEB_TEXT)
        self.assertIn("Instant Answer", route)
        self.assertIn("Wikipedia", route)

    def test_all_routes_failing_raises(self):
        with mock.patch.object(
            gen, "fetch_duckduckgo_html", _raise("html")
        ), mock.patch.object(gen, "fetch_duckduckgo_instant", _raise("instant")):
            with self.assertRaises(RuntimeError):
                gen.fetch_web_source("jazz drumming")

    def test_instant_answer_parses_recorded_response(self):
        payload = FIXTURE.read_bytes()
        fake_response = io.BytesIO(payload)
        fake_response.__enter__ = lambda s: s
        fake_response.__exit__ = lambda s, *a: False
        with mock.patch.object(gen, "urlopen", return_value=fake_response):
            text, detail = gen.fetch_duckduckgo_instant("jazz drumming")
        self.assertIn("Jazz drumming is the art of playing percussion", text)
        self.assertIn("Wikipedia", detail)
        self.assertIn("https://en.wikipedia.org/wiki/Jazz_drumming", detail)
        generated = gen.generate_text("jazz drumming", text, count=5, seed=7)
        self.assertTrue(gen.verify_traceability(generated, text))

    def test_instant_answer_empty_response_raises(self):
        payload = json.dumps({"AbstractText": "", "RelatedTopics": []}).encode()
        fake_response = io.BytesIO(payload)
        fake_response.__enter__ = lambda s: s
        fake_response.__exit__ = lambda s, *a: False
        with mock.patch.object(gen, "urlopen", return_value=fake_response):
            with self.assertRaises(RuntimeError):
                gen.fetch_duckduckgo_instant("some obscure topic")


if __name__ == "__main__":
    unittest.main()
