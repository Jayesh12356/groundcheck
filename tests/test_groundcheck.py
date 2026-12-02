from pathlib import Path
import json
import subprocess
import sys

import pytest

from groundcheck import evaluate
from groundcheck.extract import extract_claims

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


@pytest.mark.parametrize(
    ("case", "verdicts", "percentage"),
    [
        ("fully_supported", ["supported", "supported"], 100),
        ("unsupported", ["unsupported"], 0),
        ("mixed", ["supported", "contradicted", "unsupported"], 100 / 3),
        ("contradiction", ["contradicted"], 0),
        ("off_topic", ["unsupported"], 0),
    ],
)
def test_examples(case, verdicts, percentage):
    report = evaluate(
        (EXAMPLES / "policy.txt").read_text(encoding="utf-8-sig"),
        (EXAMPLES / f"{case}.txt").read_text(encoding="utf-8-sig"),
    )
    assert [result["verdict"] for result in report["claims"]] == verdicts
    assert report["summary"] == {
        "total_claims": len(verdicts),
        "verdict_counts": {
            verdict: verdicts.count(verdict)
            for verdict in ("supported", "unsupported", "contradicted")
        },
        "groundedness_percentage": pytest.approx(percentage),
    }
    for result in report["claims"]:
        assert result["claim"] and result["explanation"]
        assert bool(result["evidence"]) == (case != "off_topic")
        assert all(item["passage"] >= 1 and item["text"] for item in result["evidence"])


@pytest.mark.parametrize(
    ("reference", "claim", "expected"),
    [
        ("The fee is $8.", "The fee is $12.", "contradicted"),
        ("The fee is at most $8.", "The fee is exactly $8.", "unsupported"),
        ("The fee is at most $8.", "The fee is exactly $12.", "contradicted"),
        ("The fee is at most $8.", "The fee is at most $12.", "supported"),
        ("The fee is at most $12.", "The fee is at most $8.", "unsupported"),
        ("The fee is at least $12.", "The fee is at most $8.", "contradicted"),
        ("The fee is at least $8.", "The fee is at most $8.", "unsupported"),
        ("The fee is about $8.", "The fee is $12.", "unsupported"),
        ("The estimated fee is $8.", "The estimated fee is $12.", "unsupported"),
        ("Support can issue exactly $8.", "Support can issue exactly $12.", "unsupported"),
        ("Refunds take 5 days.", "Refunds take 7 days.", "unsupported"),
        ("Refunds take up to 5 business days.", "Refunds take exactly 7 calendar days.", "unsupported"),
        ("Refunds take up to 5 days for kits.", "Refunds take exactly 7 days for tools.", "unsupported"),
        ("The fee for 2025 is $8.", "The fee for 2026 is $12.", "unsupported"),
        ("The fee is $8.", "The fee is €12.", "unsupported"),
        ("The fee is exactly $1,200.50.", "The fee is at least $1,200.", "supported"),
        ("Gift cards aren't refundable.", "Gift cards are refundable.", "contradicted"),
        ("Support can replace kits.", "Support cannot replace kits.", "contradicted"),
        ("Support can replace kits.", "Support cannot replace kits after checkout.", "unsupported"),
        ("Customers who are registered receive credit.", "Customers who are not registered receive credit.", "unsupported"),
        ("Not all kits are refundable.", "All kits are refundable.", "unsupported"),
        ("Support can replace opened kits.", "Support can replace unopened kits.", "unsupported"),
        ("Kits are refundable?", "Kits are refundable.", "unsupported"),
        ("Kits are refundable if sealed.", "Kits are refundable if opened.", "unsupported"),
        ("Kits are refundable if sealed.", "Kits are refundable.", "unsupported"),
        ("Kits are refundable if sealed.", "Kits are not refundable if sealed.", "contradicted"),
        ("For premium members only:\n\n- Kits are refundable.", "Kits are refundable.", "unsupported"),
        ("The warranty is refundable.", "The replacement fee is refundable.", "unsupported"),
    ],
)
def test_verification(reference, claim, expected):
    result, = evaluate(reference, claim)["claims"]
    assert result["claim"] == claim
    assert result["verdict"] == expected


def test_incidental_overlap_returns_no_evidence():
    result, = evaluate("The warranty is refundable.", "The replacement fee is refundable.")["claims"]
    assert result["evidence"] == []


def test_coordinated_claim_keeps_its_condition():
    claim = "Once approval is granted, kits are refundable and shipping is free."
    result, = evaluate("Shipping is free.", claim)["claims"]
    assert result["claim"] == claim
    assert result["verdict"] == "unsupported"


def test_conflicting_reference():
    report = evaluate(
        "Support can replace kits. Support cannot replace kits.",
        "Support can replace kits.",
    )
    result, = report["claims"]
    assert result["verdict"] == "unsupported"
    assert [item["passage"] for item in result["evidence"]] == [1, 2]


def test_extraction():
    assert extract_claims(
        "1. The fee is $8.50.\n- Gift cards are excluded, and kits are refundable.\n"
        "- Can I make a return?"
    ) == ["The fee is $8.50.", "Gift cards are excluded", "kits are refundable."]


def test_empty_inputs():
    assert evaluate("", " \n") == {
        "claims": [],
        "summary": {
            "total_claims": 0,
            "verdict_counts": {"supported": 0, "unsupported": 0, "contradicted": 0},
            "groundedness_percentage": 0.0,
        },
    }
    result, = evaluate(" \n", "Kits are refundable.")["claims"]
    assert result["verdict"] == "unsupported"
    assert result["evidence"] == []


@pytest.mark.parametrize("flags", [[], ["--json"]], ids=["human", "json"])
def test_cli(flags):
    completed = subprocess.run(
        [sys.executable, "-m", "groundcheck", "examples/policy.txt", "examples/mixed.txt", *flags],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert not completed.stderr
    if flags:
        report = json.loads(completed.stdout)
        assert report["summary"]["total_claims"] == 3
        assert [result["verdict"] for result in report["claims"]] == [
            "supported", "contradicted", "unsupported"
        ]
        assert report["claims"][1]["evidence"][0]["passage"] == 3
    else:
        assert all(f"[{verdict}]" in completed.stdout for verdict in (
            "supported", "contradicted", "unsupported"
        ))
        assert "Groundedness: 33.3%" in completed.stdout
        assert "Reference passage 3:" in completed.stdout
