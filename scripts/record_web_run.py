"""Record the web-sourced generation run.

Runs the generator the way a user does, on a topic with no bundled
corpus ("jazz drumming"), so sourcing is automatic: DuckDuckGo
supplies the source text, and the record carries the fetched text,
the route that supplied it, the generated sentences with their
noun-phrase and verb-phrase provenance, and the traceability check
against the fetched text.

Usage: python scripts/record_web_run.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from screen_sense import generator as gen  # noqa: E402

TOPIC = "jazz drumming"
SEED = 7
COUNT = 5


def main() -> int:
    source_text, source_kind = gen.source_text_for_topic(TOPIC, use_web=None)
    if not source_kind.startswith("web:"):
        print(f"web sourcing did not engage; source kind: {source_kind}")
        return 1
    generated = gen.generate_text(TOPIC, source_text, count=COUNT, seed=SEED)
    noun_phrases, verb_phrases = gen.extract_phrases(source_text)
    record = {
        "command": (
            f'PYTHONPATH=src python -m screen_sense generate '
            f'--topic "{TOPIC}" --sentences {COUNT} --seed {SEED} '
            f"--provenance"
        ),
        "topic": TOPIC,
        "seed": SEED,
        "count": COUNT,
        "source": source_kind,
        "fetched_text": source_text,
        "noun_phrase_count": len(noun_phrases),
        "verb_phrase_count": len(verb_phrases),
        "traceable": gen.verify_traceability(generated, source_text),
        "sentences": [s.sentence for s in generated.sentences],
        "provenance": [
            {
                "sentence": s.sentence,
                "noun_phrase": s.noun_phrase,
                "verb_phrase": s.verb_phrase,
            }
            for s in generated.sentences
        ],
    }
    out = ROOT / "results" / "web_run.json"
    out.write_text(json.dumps(record, indent=1), encoding="utf-8")
    print(f"web_run.json: source {source_kind}")
    print(f"  {len(noun_phrases)} noun phrases, {len(verb_phrases)} verb "
          f"phrases, traceable {record['traceable']}")
    for sentence in record["sentences"]:
        print(f"  - {sentence}")
    return 0 if record["traceable"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
