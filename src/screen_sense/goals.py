"""Goal parsing and the goal graph: the language layer reads the task.

The same NLTK pipeline that generates sentences in ``generator.py``
(tokenize, POS tag, the RegexpParser NP/VP chunk grammar) also parses
goal statements. A goal's noun phrases are the things it names; its
verb phrases are the actions it takes. Generation and comprehension
are one mechanism here, which is the article's design: the layer that
writes about a topic is the layer that understands how goals connect.

Goals connect in a graph:

* Shared-thing edge: two goals that name the same noun phrase are
  connected. When that noun phrase is one goal's primary target (its
  first noun phrase) and only context in the other goal, the goal
  that targets it runs first: it produces or opens what the other
  goal needs. Example: "open the settings panel" targets "the
  settings panel"; "click the save button in the settings panel"
  names it as context, so the opener runs first even when listed
  second.
* Action edge: when one goal's verb phrase acts on a noun phrase
  another goal targets, the targeted goal runs first.

The execution order is a topological order of these edges, keeping
the given order wherever no edge constrains it. Unrelated goals share
nothing, get no edges, and keep their given order.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .generator import extract_phrases

DETERMINERS = {"the", "a", "an"}


def _norm_phrase(phrase: str) -> str:
    return re.sub(r"\s+", " ", phrase.strip().lower())


@dataclass
class ParsedGoal:
    """One goal statement, parsed by the NLTK phrase pipeline."""

    statement: str
    noun_phrases: list[str] = field(default_factory=list)
    verb_phrases: list[str] = field(default_factory=list)
    find: str | None = None
    expect: str | None = None

    @property
    def primary_noun_phrase(self) -> str | None:
        """The goal's primary target: its first noun phrase."""
        return self.noun_phrases[0] if self.noun_phrases else None

    @property
    def criterion(self) -> str:
        """The word the screen search looks for.

        An explicit ``find`` wins. Otherwise the criterion is the
        first content word of the primary noun phrase ("settings"
        from "the settings panel", "save" from "the save button").
        """
        if self.find:
            return self.find
        primary = self.primary_noun_phrase
        if primary:
            words = [
                w for w in _norm_phrase(primary).split()
                if w not in DETERMINERS
            ]
            if words:
                return words[0]
        return self.statement.strip()

    def as_dict(self) -> dict:
        return {
            "statement": self.statement,
            "noun_phrases": self.noun_phrases,
            "verb_phrases": self.verb_phrases,
            "primary_noun_phrase": self.primary_noun_phrase,
            "criterion": self.criterion,
            "expect": self.expect,
        }


def parse_goal(
    statement: str, find: str | None = None, expect: str | None = None
) -> ParsedGoal:
    """Parse one goal statement into noun phrases and verb phrases."""
    noun_phrases, verb_phrases = extract_phrases(statement)
    return ParsedGoal(
        statement=statement,
        noun_phrases=[_norm_phrase(p) for p in noun_phrases],
        verb_phrases=[_norm_phrase(p) for p in verb_phrases],
        find=find,
        expect=expect,
    )


@dataclass
class GoalEdge:
    """A dependency: goal ``before`` runs before goal ``after``."""

    before: int
    after: int
    reason: str
    shared: str

    def as_dict(self) -> dict:
        return {
            "before": self.before,
            "after": self.after,
            "reason": self.reason,
            "shared": self.shared,
        }


def goal_edges(goals: list[ParsedGoal]) -> list[GoalEdge]:
    """Derive dependency edges between parsed goals.

    An edge (i before j) is added when goal j names, as context, a
    noun phrase that goal i targets as its primary noun phrase, or
    when goal j's verb phrase acts on goal i's primary noun phrase.
    """
    edges: list[GoalEdge] = []
    seen: set[tuple[int, int]] = set()

    def add(before: int, after: int, reason: str, shared: str) -> None:
        if before == after or (before, after) in seen:
            return
        seen.add((before, after))
        edges.append(GoalEdge(before, after, reason, shared))

    for i, producer in enumerate(goals):
        primary = producer.primary_noun_phrase
        if not primary:
            continue
        for j, consumer in enumerate(goals):
            if i == j:
                continue
            consumer_nps = consumer.noun_phrases
            if primary in consumer_nps and consumer.primary_noun_phrase != primary:
                add(i, j, "shared noun phrase: consumer names it as "
                          "context, producer targets it", primary)
            for vp in consumer.verb_phrases:
                if primary in vp and consumer.primary_noun_phrase != primary:
                    add(i, j, "verb phrase acts on the producer's "
                              "primary noun phrase", primary)
    return edges


def execution_order(goals: list[ParsedGoal]) -> tuple[list[int], list[GoalEdge]]:
    """Topologically order goal indices by the goal graph.

    Stable: goals with no constraint between them keep their given
    order. A cycle (mutual dependency) falls back to the given order
    for the goals in the cycle rather than failing.
    """
    edges = goal_edges(goals)
    n = len(goals)
    indegree = [0] * n
    followers: list[list[int]] = [[] for _ in range(n)]
    for edge in edges:
        followers[edge.before].append(edge.after)
        indegree[edge.after] += 1
    order: list[int] = []
    remaining = set(range(n))
    while remaining:
        ready = [i for i in sorted(remaining) if indegree[i] == 0]
        if not ready:  # cycle: fall back to given order for the rest
            order.extend(sorted(remaining))
            break
        nxt = ready[0]
        order.append(nxt)
        remaining.remove(nxt)
        for follower in followers[nxt]:
            indegree[follower] -= 1
    return order, edges
