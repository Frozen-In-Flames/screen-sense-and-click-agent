"""Topic text generator: NLTK phrase recombination from the article.

The article's Part 1 defines ``generate_sentence(text)``: tokenize the
text into sentences and words, tag each word, chunk named entities,
extract noun phrases and verb phrases with a RegexpParser grammar, pick
one noun phrase and one verb phrase at random, and join them into a
sentence. ``generate_text(topic)`` builds several such sentences under a
title and a byline.

Fixes applied here, because the article's code does not run as-is
(see README for the full list):

* The article's verb-phrase grammar is ``VP: {<VB.*><NP|PP|CLAUSE>+$}``.
  The trailing ``$`` anchors the phrase to the end of the sentence's tag
  string, so the parser returns zero verb phrases on ordinary prose
  (verified: 0 VPs on a four-sentence test corpus). The shipped grammar
  drops the ``$``: ``VP: {<VB.*><NP|PP|CLAUSE>+}``.
* The article's ``generate_text`` calls ``requests.get`` without
  importing ``requests``. This module imports what it uses.
* The article fetches its source text from the Bing Search API with a
  subscription key. This build never uses Bing and never asks for a key:
  the default source is a bundled local corpus, and ``--web`` uses a
  key-free DuckDuckGo HTML search with local-corpus fallback.
* The article's byline is "Zara Bing and Aries Hilton". This build
  attributes generated text to Aries Hilton only; "Zara Bing" appears
  solely as source attribution in the README, where the article credits
  "Aries Hilton and Zara Bing".

Every generated sentence is traceable: its noun phrase and verb phrase
both occur in the source text. ``verify_traceability`` checks that, and
the test suite asserts it for several seeds.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

import nltk
from nltk import RegexpParser, ne_chunk_sents, pos_tag, sent_tokenize, word_tokenize

# The article's noun-phrase grammar, unchanged.
NP_GRAMMAR = r"NP: {<DT>?<JJ>*<NN.*>+}"
# The article's verb-phrase grammar, with the trailing "$" removed.
# With "$" the parser returns zero verb phrases (see module docstring).
VP_GRAMMAR = r"VP: {<VB.*><NP|PP|CLAUSE>+}"

GRAMMAR = "\n".join([NP_GRAMMAR, VP_GRAMMAR])

BYLINE = "Aries Hilton"

DEFAULT_CORPUS = Path(__file__).resolve().parents[2] / "corpus" / "space_exploration.txt"


@dataclass
class GeneratedSentence:
    """One recombined sentence plus its provenance."""

    sentence: str
    noun_phrase: str
    verb_phrase: str


@dataclass
class GeneratedText:
    """A generated piece: title, byline, sentences, provenance."""

    title: str
    byline: str
    sentences: list[GeneratedSentence] = field(default_factory=list)

    def as_text(self) -> str:
        lines = [self.title, f"By {self.byline}", ""]
        lines.extend(s.sentence for s in self.sentences)
        return "\n".join(lines)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


@lru_cache(maxsize=8)
def extract_phrases(text: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Extract noun phrases and verb phrases from ``text``.

    Runs the article's pipeline: sentence tokenize, word tokenize, POS
    tag, named-entity chunk (kept as a pipeline step, as in the article),
    then RegexpParser with the NP/VP grammar. Chunking runs batched
    (``ne_chunk_sents``) instead of once per sentence: identical output,
    far less overhead. Results are cached per source text so repeated
    generation over one corpus stays cheap.
    """
    parser = RegexpParser(GRAMMAR)
    noun_phrases: list[str] = []
    verb_phrases: list[str] = []
    tagged_sentences = [
        pos_tag(word_tokenize(sentence)) for sentence in sent_tokenize(text)
    ]
    list(ne_chunk_sents(tagged_sentences))  # pipeline step, as in the article
    for tagged in tagged_sentences:
        tree = parser.parse(tagged)
        for subtree in tree.subtrees():
            if subtree.label() == "NP":
                noun_phrases.append(" ".join(w for w, _ in subtree.leaves()))
            elif subtree.label() == "VP":
                verb_phrases.append(" ".join(w for w, _ in subtree.leaves()))
    return tuple(noun_phrases), tuple(verb_phrases)


def generate_sentence(text: str, rng: random.Random) -> GeneratedSentence:
    """Recombine one noun phrase and one verb phrase into a sentence."""
    noun_phrases, verb_phrases = extract_phrases(text)
    if not noun_phrases:
        raise ValueError("no noun phrases found in source text")
    if not verb_phrases:
        raise ValueError("no verb phrases found in source text")
    noun_phrase = rng.choice(noun_phrases)
    verb_phrase = rng.choice(verb_phrases)
    sentence = f"{noun_phrase} {verb_phrase}."
    return GeneratedSentence(
        sentence=sentence, noun_phrase=noun_phrase, verb_phrase=verb_phrase
    )


def generate_text(
    topic: str,
    source_text: str,
    count: int = 5,
    seed: int | None = None,
) -> GeneratedText:
    """Generate ``count`` recombined sentences on ``topic``.

    ``count`` is clamped to the article's 3 to 10 range. A fixed ``seed``
    makes generation deterministic for tests and recorded runs.
    """
    count = max(3, min(10, count))
    rng = random.Random(seed)
    sentences = [generate_sentence(source_text, rng) for _ in range(count)]
    return GeneratedText(
        title=topic.title(), byline=BYLINE, sentences=sentences
    )


def verify_traceability(generated: GeneratedText, source_text: str) -> bool:
    """True when every sentence's NP and VP occur in the source text."""
    source = _norm(source_text)
    for sentence in generated.sentences:
        if _norm(sentence.noun_phrase) not in source:
            return False
        if _norm(sentence.verb_phrase) not in source:
            return False
    return True


def load_corpus(path: str | Path = DEFAULT_CORPUS) -> str:
    """Read a local corpus file (the default source text)."""
    return Path(path).read_text(encoding="utf-8")


class _DuckDuckGoParser(HTMLParser):
    """Collect result snippets from a DuckDuckGo HTML search page."""

    def __init__(self) -> None:
        super().__init__()
        self.snippets: list[str] = []
        self._in_result = False
        self._buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        attrs_dict = dict(attrs)
        if tag == "a" and attrs_dict.get("class") == "result__snippet":
            self._in_result = True
            self._buffer = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._in_result:
            text = "".join(self._buffer).strip()
            if text:
                self.snippets.append(text)
            self._in_result = False

    def handle_data(self, data: str) -> None:
        if self._in_result:
            self._buffer.append(data)


def fetch_web_source(topic: str, timeout: float = 15.0) -> str:
    """Fetch source text for ``topic`` via a key-free DuckDuckGo search.

    Returns the concatenated result snippets. Raises RuntimeError when
    the search fails or returns no snippets, so the caller can fall back
    to the bundled local corpus. No API key is used anywhere.
    """
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(topic)}"
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            html = response.read().decode("utf-8", errors="replace")
    except Exception as exc:  # network failure: caller falls back
        raise RuntimeError(f"DuckDuckGo search failed: {exc}") from exc
    parser = _DuckDuckGoParser()
    parser.feed(html)
    if not parser.snippets:
        raise RuntimeError("DuckDuckGo search returned no snippets")
    return "\n".join(parser.snippets)


def source_text_for_topic(topic: str, use_web: bool) -> tuple[str, str]:
    """Return (source_text, source_kind) for ``topic``.

    ``source_kind`` is "web" when the DuckDuckGo search supplied the
    text, else "local corpus". Web failure falls back to the corpus.
    """
    if use_web:
        try:
            return fetch_web_source(topic), "web"
        except RuntimeError:
            pass
    return load_corpus(), "local corpus"
