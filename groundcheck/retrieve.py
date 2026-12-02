"""Rank reference passages using shared terms and document frequency."""

from collections import Counter
from dataclasses import dataclass
from math import log
import re

from .extract import passages

_STOP_WORDS = frozenset("a an the is are was were be been of to in on and or for it".split())
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?")


def _terms(text: str) -> set[str]:
    return set(_WORD.findall(text.casefold())) - _STOP_WORDS


@dataclass(frozen=True)
class Evidence:
    passage: int
    text: str


class ReferenceIndex:
    def __init__(self, reference: str):
        self.entries = [
            (Evidence(number, passage), _terms(passage))
            for number, passage in enumerate(passages(reference), start=1)
        ]
        frequency = Counter(term for _, terms in self.entries for term in terms)
        self.weights = {
            term: 1 + log((len(self.entries) + 1) / (count + 1))
            for term, count in frequency.items()
        }

    def retrieve(self, claim: str) -> list[Evidence]:
        terms = _terms(claim)
        ranked = []
        for evidence, candidate in self.entries:
            shared = terms & candidate
            if shared:
                weight = sum(self.weights[term] for term in sorted(shared))
                ranked.append((weight / len(terms | candidate), evidence))
        ranked.sort(key=lambda item: (-item[0], item[1].passage))
        return [evidence for _, evidence in ranked]


def related(claim: str, evidence: Evidence) -> bool:
    """Require more than incidental overlap for unverified context."""
    return len(_terms(claim) & _terms(evidence.text)) >= 2
