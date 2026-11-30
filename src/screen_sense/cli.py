"""Command line entry point for Screen Sense and Click Agent.

Usage:
  screen-sense generate --topic "space exploration" [--seed 7] [--web]
  screen-sense sense --image screen.png --find Settings
  screen-sense act --image screen.png --find Settings [--click --region X,Y,W,H]

Exit codes: 0 found/located (and clicked when requested), 2 criterion
not found or template not located, 3 click refused (no region, or point
outside the region).
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from . import act as act_mod
from . import generator as gen
from . import sense as sense_mod


def _parse_region(text: str) -> tuple[int, int, int, int]:
    parts = text.split(",")
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("--region needs X,Y,W,H")
    try:
        return tuple(int(p) for p in parts)  # type: ignore[return-value]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("--region needs integers") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="screen-sense",
        description="Sense the screen with OCR, find a word, click it. "
        "Dry run is the default; nothing clicks without --click.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_gen = sub.add_parser("generate", help="generate topic text (NLTK)")
    p_gen.add_argument("--topic", required=True)
    p_gen.add_argument("--sentences", type=int, default=5)
    p_gen.add_argument("--seed", type=int, default=None)
    p_gen.add_argument("--web", action="store_true",
                       help="fetch source text via DuckDuckGo (no key); "
                       "falls back to the local corpus on failure")
    p_gen.add_argument("--source-file", default=None,
                       help="read source text from this file instead")
    p_gen.add_argument("--provenance", action="store_true",
                       help="print NP/VP provenance as JSON")

    p_sense = sub.add_parser("sense", help="OCR a screen image, find a word")
    p_sense.add_argument("--image", required=True)
    p_sense.add_argument("--find", required=True)
    p_sense.add_argument("--regex", action="store_true")

    p_act = sub.add_parser("act", help="run the eight-step see-and-click loop")
    p_act.add_argument("--image", default=None,
                       help="screen image file (omit with --live)")
    p_act.add_argument("--live", action="store_true",
                       help="capture the live screen with PyAutoGUI")
    p_act.add_argument("--find", required=True)
    p_act.add_argument("--regex", action="store_true")
    p_act.add_argument("--click", action="store_true",
                       help="actually move and click (needs --region)")
    p_act.add_argument("--region", type=_parse_region, default=None,
                       help="target region X,Y,W,H; the click point must "
                       "fall inside it")
    p_act.add_argument("--threshold", type=float,
                       default=act_mod.DEFAULT_THRESHOLD)
    return parser


def cmd_generate(args: argparse.Namespace) -> int:
    if args.source_file:
        source_text = Path(args.source_file).read_text(encoding="utf-8")
        source_kind = f"file {args.source_file}"
    else:
        source_text, source_kind = gen.source_text_for_topic(
            args.topic, use_web=args.web
        )
    generated = gen.generate_text(
        args.topic, source_text, count=args.sentences, seed=args.seed
    )
    traceable = gen.verify_traceability(generated, source_text)
    if args.provenance:
        print(json.dumps({
            "title": generated.title,
            "byline": generated.byline,
            "source": source_kind,
            "traceable": traceable,
            "sentences": [
                {
                    "sentence": s.sentence,
                    "noun_phrase": s.noun_phrase,
                    "verb_phrase": s.verb_phrase,
                }
                for s in generated.sentences
            ],
        }, indent=2))
    else:
        print(generated.as_text())
        print(f"\n[source: {source_kind}; traceable: {traceable}]")
    return 0 if traceable else 1


def cmd_sense(args: argparse.Namespace) -> int:
    words = sense_mod.ocr_words(args.image)
    match = sense_mod.find_criterion(words, args.find, regex=args.regex)
    result = {
        "image": args.image,
        "criterion": args.find,
        "words_found": len(words),
        "match": match.as_dict() if match else None,
    }
    print(json.dumps(result, indent=2))
    return 0 if match else 2


def cmd_act(args: argparse.Namespace) -> int:
    if args.live:
        screen = act_mod.PyAutoGUIBackend()
        shot = screen.screenshot()
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        shot.save(tmp.name)
        image_path = tmp.name
    else:
        if not args.image:
            print("act needs --image or --live", file=sys.stderr)
            return 2
        from PIL import Image

        screen = act_mod.FakeScreen(Image.open(args.image))
        image_path = args.image
    result = act_mod.run_loop(
        screen=screen,
        image_path=image_path,
        criterion=args.find,
        click=args.click,
        region=args.region,
        regex=args.regex,
        threshold=args.threshold,
    )
    print(json.dumps(result.as_dict(), indent=2))
    if result.match is None or result.located is None:
        return 2
    if args.click and not result.clicked:
        return 3
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "generate":
        return cmd_generate(args)
    if args.command == "sense":
        return cmd_sense(args)
    if args.command == "act":
        return cmd_act(args)
    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
