"""Score the independent, hand-labeled examples with the public evaluator."""

import json
from pathlib import Path

from groundcheck import evaluate


def main() -> None:
    cases = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
    correct = false_supported = non_supported_labels = 0
    for case in cases:
        expected = case["expected"]
        report = evaluate(case["reference"], case["answer"])
        predicted = [claim["verdict"] for claim in report["claims"]]
        if expected != "supported":
            non_supported_labels += 1
            false_supported += "supported" in predicted
        if predicted == [expected]:
            correct += 1
        else:
            actual = ", ".join(predicted) or "no claims"
            print(f"{case['id']}: expected {expected}, got {actual} ({len(predicted)} claims)")

    print(f"Verdict accuracy: {correct}/{len(cases)} ({correct / len(cases):.1%})")
    print(
        f"False supported: {false_supported}/{non_supported_labels} "
        "cases labeled unsupported or contradicted"
    )


if __name__ == "__main__":
    main()
