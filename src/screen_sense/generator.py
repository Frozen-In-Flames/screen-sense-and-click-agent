"""Topic text generator: NLTK phrase recombination from the article.

The article's Part 1 defines ``generate_sentence(text)``: tokenize the
text into sentences and words, tag each word, chunk named entities,
extract noun phrases and verb phrases with a RegexpParser grammar, pick
one noun phrase and one verb phrase at random, and join them into a
sentence. ``generate_text(topic)`` builds several such sentences under a
title and a byline.

The article's code samples were produced with earlier AI tools, and
the samples as published do not run as-is. Those failures are in the
samples, a degraded copy of the work, not in the method the article
describes; this module reconstructs the described method faithfully.
Fixes applied to the published samples (see README for the full list):

* The samples' verb-phrase grammar is ``VP: {<VB.*><NP|PP|CLAUSE>+$}``.
  The trailing ``$`` anchors the phrase to the end of the sentence's tag
  string, so the parser returns zero verb phrases on ordinary prose
  (verified: 0 VPs on a four-sentence test corpus). The shipped grammar
  drops the ``$``: ``VP: {<VB.*><NP|PP|CLAUSE>+}``.
* The samples' ``generate_text`` calls ``requests.get`` without
  importing ``requests``. This module imports what it uses.
* The samples fetch source text from the Bing Search API with a
  subscription key. This build never uses Bing and never asks for a
  key: sourcing is self-sourcing, as the article's ``generate_text``
  describes. A topic with a bundled corpus generates from that corpus;
  any other topic automatically fetches its source text from
  DuckDuckGo (key-free: the HTML search, then the Instant Answer API),
  and the returned source kind names what supplied the text. The
  bundled default corpus is used only when the fetch fails or returns
  nothing usable, and the fallback is stated, never silent. ``--web``
  forces DuckDuckGo sourcing for any topic.
* The samples' byline is "Zara Bing and Aries Hilton". This build
  attributes generated text to Aries Hilton only; "Zara Bing" appears
  solely as source attribution in the README, where the article credits
  "Aries Hilton and Zara Bing".

Every generated sentence is traceable: its noun phrase and verb phrase
both occur in the source text. ``verify_traceability`` checks that, and
the test suite asserts it for several seeds.
"""

from __future__ import annotations

import json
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

CORPUS_DIR = Path(__file__).resolve().parents[2] / "corpus"
DEFAULT_CORPUS = CORPUS_DIR / "space_exploration.txt"

# Bundled corpora, selected by topic. v1.0.0 always used the space
# exploration corpus whatever the topic said (the same defect Aries
# Hilton reported on the web demo); v1.1.0 selects by topic. An
# unmatched topic self-sources from DuckDuckGo (v1.1.1, the article's
# design); the bundled default is the last resort, with the fallback
# stated in the returned source kind, never a silent swap.
TOPIC_CORPORA = {
    "space exploration": "space_exploration.txt",
    "music production": "music_production.txt",
    "gardening": "gardening.txt",
}
TOPIC_ALIASES = {
    "space": "space exploration",
    "astronomy": "space exploration",
    "music": "music production",
    "audio production": "music production",
    "garden": "gardening",
    "vegetable gardening": "gardening",
}
DEFAULT_TOPIC = "space exploration"


def corpus_for_topic(topic: str) -> tuple[Path, str, bool]:
    """Map ``topic`` to a bundled corpus file.

    Returns (path, canonical_topic, matched). ``matched`` is False when
    no bundled corpus matches and the default corpus is returned.
    """
    key = " ".join(topic.lower().split())
    canonical = TOPIC_ALIASES.get(key, key)
    if canonical in TOPIC_CORPORA:
        return CORPUS_DIR / TOPIC_CORPORA[canonical], canonical, True
    return DEFAULT_CORPUS, DEFAULT_TOPIC, False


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
    """Normalize for the traceability containment check.

    Punctuation is removed and whitespace collapsed, so the check is a
    word-sequence check: a phrase is traceable when its words occur in
    order in the source text. Web-sourced text is punctuated prose the
    phrase extractor spans across commas and dashes; without this, a
    genuinely extracted phrase failed containment on punctuation alone
    (measured on the DuckDuckGo "jazz drumming" text, v1.1.1).
    """
    text = re.sub(r"[^\w\s]", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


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


def fetch_duckduckgo_html(topic: str, timeout: float = 15.0) -> str:
    """Fetch source text for ``topic`` from the DuckDuckGo HTML search.

    Returns the concatenated result snippets. Raises RuntimeError when
    the search fails or returns no snippets (the endpoint serves a
    bot-challenge page to some networks, which yields zero snippets).
    No API key is used anywhere.
    """
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(topic)}"
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            html = response.read().decode("utf-8", errors="replace")
    except Exception as exc:  # network failure: caller tries the next route
        raise RuntimeError(f"DuckDuckGo HTML search failed: {exc}") from exc
    parser = _DuckDuckGoParser()
    parser.feed(html)
    if not parser.snippets:
        raise RuntimeError("DuckDuckGo HTML search returned no snippets")
    return "\n".join(parser.snippets)


def _instant_answer_texts(node) -> list[str]:
    """Collect prose texts from a DuckDuckGo RelatedTopics tree."""
    texts: list[str] = []
    if isinstance(node, dict):
        text = node.get("Text", "")
        if text and len(text) > 40 and " " in text:
            texts.append(text)
        for child in node.get("Topics", []):
            texts.extend(_instant_answer_texts(child))
    elif isinstance(node, list):
        for item in node:
            texts.extend(_instant_answer_texts(item))
    return texts


def fetch_duckduckgo_instant(topic: str, timeout: float = 15.0) -> tuple[str, str]:
    """Fetch source text for ``topic`` from the DuckDuckGo Instant
    Answer API (api.duckduckgo.com, key-free).

    Returns (text, detail): the text is the answer's abstract plus its
    related-topic prose; the detail names the abstract's source and
    URL as DuckDuckGo reports them. Raises RuntimeError when the API
    returns no usable text.
    """
    url = (
        "https://api.duckduckgo.com/?q=" + quote_plus(topic)
        + "&format=json&no_html=1&skip_disambig=1"
    )
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8", errors="replace"))
    except Exception as exc:  # network or JSON failure
        raise RuntimeError(f"DuckDuckGo Instant Answer failed: {exc}") from exc
    parts: list[str] = []
    abstract = (data.get("AbstractText") or "").strip()
    if abstract:
        parts.append(abstract)
    definition = (data.get("Definition") or "").strip()
    if definition:
        parts.append(definition)
    parts.extend(_instant_answer_texts(data.get("RelatedTopics", [])))
    text = "\n".join(parts)
    if len(text) < 200:
        raise RuntimeError("DuckDuckGo Instant Answer returned no usable text")
    source = data.get("AbstractSource") or "DuckDuckGo"
    url_out = data.get("AbstractURL") or ""
    detail = f"abstract source {source}" + (f" ({url_out})" if url_out else "")
    return text, detail


def fetch_web_source(topic: str, timeout: float = 15.0) -> tuple[str, str]:
    """Fetch source text for ``topic`` from DuckDuckGo, key-free.

    Tries the routes in order: the HTML search (result snippets), then
    the Instant Answer API (abstract plus related topics). Returns
    (text, route), where the route names the DuckDuckGo route that
    supplied the text. Raises RuntimeError when every route fails or
    returns nothing usable.
    """
    errors: list[str] = []
    try:
        return fetch_duckduckgo_html(topic, timeout), (
            "DuckDuckGo HTML search (html.duckduckgo.com)"
        )
    except RuntimeError as exc:
        errors.append(str(exc))
    try:
        text, detail = fetch_duckduckgo_instant(topic, timeout)
        return text, (
            f"DuckDuckGo Instant Answer API (api.duckduckgo.com); {detail}"
        )
    except RuntimeError as exc:
        errors.append(str(exc))
    raise RuntimeError("DuckDuckGo sourcing failed: " + "; ".join(errors))


def source_text_for_topic(
    topic: str, use_web: bool | None = None
) -> tuple[str, str]:
    """Return (source_text, source_kind) for ``topic``.

    Self-sourcing is the article's design: a topic with a bundled
    corpus generates from that corpus, and any other topic
    automatically fetches its source text from DuckDuckGo. The
    returned kind always names what supplied the text.

    ``use_web`` True forces DuckDuckGo sourcing for any topic;
    ``use_web`` False never fetches (offline: bundled corpora only);
    ``use_web`` None (the default) is automatic. The bundled default
    corpus is used only when the fetch fails or returns nothing
    usable, and the returned kind states the fallback and why.
    """
    path, canonical, matched = corpus_for_topic(topic)
    if use_web is True or (use_web is None and not matched):
        try:
            text, route = fetch_web_source(topic)
            return text, f"web: {route}"
        except RuntimeError:
            if matched:
                return load_corpus(path), (
                    f"local corpus {path.name} (topic: {canonical}; "
                    "DuckDuckGo fetch failed, bundled corpus used)"
                )
            return load_corpus(path), (
                f"local corpus {path.name} (fallback: no bundled corpus "
                f"matches topic {topic!r} and the DuckDuckGo fetch "
                f"failed; default {canonical})"
            )
    if matched:
        return load_corpus(path), f"local corpus {path.name} (topic: {canonical})"
    return load_corpus(path), (
        f"local corpus {path.name} (fallback: no bundled corpus matches "
        f"topic {topic!r}; default {canonical})"
    )
