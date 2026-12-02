"""Evaluate plain-text answers against a reference document."""

from dataclasses import asdict

from .extract import extract_claims
from .retrieve import ReferenceIndex
from .verify import verify

__all__ = ["evaluate"]


def evaluate(reference: str, answer: str) -> dict:
    """Return claim results and an overall summary as JSON-ready data."""
    index = ReferenceIndex(reference)
    counts = dict.fromkeys(("supported", "unsupported", "contradicted"), 0)
    results = []
    for claim in extract_claims(answer):
        verdict, evidence, explanation = verify(claim, index.retrieve(claim))
        counts[verdict] += 1
        results.append({
            "claim": claim,
            "verdict": verdict,
            "evidence": [asdict(item) for item in evidence],
            "explanation": explanation,
        })

    total = len(results)
    return {
        "claims": results,
        "summary": {
            "total_claims": total,
            "verdict_counts": counts,
            "groundedness_percentage": 100 * counts["supported"] / total if total else 0.0,
        },
    }
