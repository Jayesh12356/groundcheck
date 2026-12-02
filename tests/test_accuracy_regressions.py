import pytest

from groundcheck import evaluate


@pytest.mark.parametrize("separator", ["\n", "\n\n"])
def test_heading_scope_stays_with_prose(separator):
    heading = "For local subscribers only:"
    statement = "Equipment collection is included."
    independent = "The hotline opens at noon."
    reference = f"{heading}{separator}{statement}\n\n{independent}"

    result, = evaluate(reference, statement)["claims"]
    assert result["verdict"] == "unsupported"
    assert result["evidence"][0]["text"] == f"{heading} {statement}"

    scoped, = evaluate(reference, f"{heading} {statement}")["claims"]
    assert scoped["verdict"] == "supported"
    unscoped, = evaluate(reference, independent)["claims"]
    assert unscoped["verdict"] == "supported"


def test_upper_limit_does_not_imply_a_lower_limit():
    reference = "The change in store balance is no more than $6."
    result, = evaluate(reference, "The change in store balance is at least $0.")["claims"]
    assert result["verdict"] == "unsupported"


@pytest.mark.parametrize(
    ("reference_duration", "claim_duration", "verdict"),
    [
        ("exactly 1.25 hours", "exactly 75 minutes", "supported"),
        ("exactly 75 minutes", "at most 1.5 hours", "supported"),
        ("at most 1.25 hours", "exactly 90 minutes", "contradicted"),
        ("at most 1.25 hours", "exactly 60 minutes", "unsupported"),
        ("exactly 1 business day", "exactly 24 hours", "unsupported"),
        ("exactly 60 minutes for tenants", "exactly 1 hour for owners", "unsupported"),
        ("exactly 0.333333333333333333333333333333 hours", "exactly 20 minutes", "contradicted"),
    ],
)
def test_duration_comparisons_respect_bounds_and_scope(reference_duration, claim_duration, verdict):
    reference = f"The elevator booking slot is {reference_duration}."
    claim = f"The elevator booking slot is {claim_duration}."
    result, = evaluate(reference, claim)["claims"]
    assert result["verdict"] == verdict
    assert result["claim"] == claim
    assert result["evidence"][0]["text"] == reference
