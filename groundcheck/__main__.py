"""Command-line entry point for GroundCheck."""

import argparse
import json
from pathlib import Path

from . import evaluate


def main() -> None:
    parser = argparse.ArgumentParser(description="Check an answer against a plain-text reference.")
    parser.add_argument("reference", type=Path, help="path to the UTF-8 reference")
    parser.add_argument("answer", type=Path, help="path to the UTF-8 answer")
    parser.add_argument("--json", action="store_true", help="emit the full report as JSON")
    args = parser.parse_args()

    try:
        report = evaluate(
            args.reference.read_text(encoding="utf-8-sig"),
            args.answer.read_text(encoding="utf-8-sig"),
        )
    except (OSError, UnicodeError) as error:
        parser.error(str(error))

    if args.json:
        print(json.dumps(report, indent=2))
        return

    for result in report["claims"]:
        print(f"[{result['verdict']}] {result['claim']}")
        for evidence in result["evidence"]:
            print(f"  Reference passage {evidence['passage']}: {evidence['text']}")
        print(f"  {result['explanation']}")

    summary = report["summary"]
    counts = ", ".join(f"{count} {verdict}" for verdict, count in summary["verdict_counts"].items())
    total = summary["total_claims"]
    noun = "claim" if total == 1 else "claims"
    print(f"Groundedness: {summary['groundedness_percentage']:.1f}% "
          f"({total} {noun}, {counts})")


if __name__ == "__main__":
    main()
