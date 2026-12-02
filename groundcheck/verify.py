"""Verify aligned policy statements with explicit polarity and quantity rules."""

from dataclasses import dataclass
from decimal import Decimal, localcontext
import re

from .retrieve import Evidence, related

_CONTRACTIONS = {
    "can't": "can not", "cannot": "can not", "won't": "will not",
    "mustn't": "must not", "shouldn't": "should not", "isn't": "is not",
    "aren't": "are not", "wasn't": "was not", "weren't": "were not",
    "don't": "do not", "doesn't": "does not", "didn't": "did not",
}
_CONTRACTION = re.compile(r"\b(?:" + "|".join(_CONTRACTIONS) + r")\b")
_AUXILIARY = re.compile(
    r"\b(can|will|must|should|is|are|was|were|do|does|did)\s+(?:(not)\s+)?"
)
_POLARITY_SCOPE = re.compile(
    r"\b(?:all|every|any|some|no|never|always|necessarily|only|unless|or)\b|[,;:]"
)
_QUANTITY = re.compile(
    r"(?<![\w.+-])(?:(exactly|at most|up to|within|no more than|at least|no less than) )?"
    r"([$€£])?(\d+(?:,\d{3})*(?:\.\d+)?)(?![\w.,])"
    r"( ?%| (?:business |calendar |working )?days?\b| (?:hours?|minutes?|"
    r"weeks?|months?|years?|dollars?|euros?|pounds?|usd|eur|gbp)\b)?"
)
_DIGIT = re.compile(r"\d")
_EQUALITY = re.compile(r"\b(?:is|are|was|were)$")
_QUANTITY_SCOPE = re.compile(
    r"\b(?:not|approximately|about|around|roughly|typically|usually|average|estimated|"
    r"more than|less than|fewer than|under|over|between|from|before|after|"
    r"or|except|unless|only|each|per|can|could|may|might|sometimes)\b"
)
_UPPER_LIMITS = {"at most", "up to", "within", "no more than"}
_LOWER_LIMITS = {"at least", "no less than"}


@dataclass(frozen=True)
class Quantity:
    frame: tuple[str, str, str]
    bounds: tuple[Decimal, Decimal] | None


def _normalize(text: str) -> str:
    text = " ".join(text.casefold().replace("’", "'").split()).rstrip(".!?")
    return _CONTRACTION.sub(lambda match: _CONTRACTIONS[match[0]], text)


def _polarity(text: str) -> tuple[str, bool] | None:
    match = _AUXILIARY.search(text)
    if not match or _POLARITY_SCOPE.search(text):
        return None
    if re.search(r"\b(?:not|if|when|while|because|that|who|which|and)\b", text[:match.start()]):
        return None
    tail = text[match.end():]
    # Removing auxiliary negation is safe only when it applies to the predicate.
    if not tail or re.search(r"\b(?:not|and)\b", tail):
        return None
    positive = f"{text[:match.start()]}{match[1]} {tail}"
    return positive, bool(match[2])


def _quantity(text: str) -> Quantity | None:
    matches = list(_QUANTITY.finditer(text))
    if len(matches) != 1:
        return None
    match = matches[0]
    operator, currency, number, unit = match.groups()
    if not (currency or unit):
        return None
    prefix = text[:match.start()].strip()
    suffix = text[match.end():].strip()
    scope = f"{prefix} {suffix}"
    if _DIGIT.search(scope) or _QUANTITY_SCOPE.search(scope):
        return None
    unit_name = (unit or "").strip()
    if unit_name not in {"usd", "gbp", "eur"}:
        unit_name = unit_name.removesuffix("s")
    value = Decimal(number.replace(",", ""))
    if not currency and unit_name == "hour":
        # Allow two extra significant digits for an exact multiplication by 60.
        with localcontext() as context:
            context.prec = len(value.as_tuple().digits) + 2
            value *= 60
        unit_name = "minute"
    bounds = None
    if operator in _UPPER_LIMITS:
        bounds = (Decimal("-Infinity"), value)
    elif operator in _LOWER_LIMITS:
        bounds = (value, Decimal("Infinity"))
    elif operator == "exactly" or _EQUALITY.search(prefix):
        bounds = (value, value)
    return Quantity((prefix, (currency or "") + unit_name, suffix), bounds)


def _compare(claim: str, reference: str) -> tuple[str, str] | None:
    if claim == reference:
        return "supported", "The reference states the same fact."

    claim_polarity, reference_polarity = _polarity(claim), _polarity(reference)
    if claim_polarity and reference_polarity:
        if claim_polarity[0] == reference_polarity[0] and claim_polarity[1] != reference_polarity[1]:
            return "contradicted", "The reference explicitly negates the claim or affirms what it denies."

    claim_quantity, reference_quantity = _quantity(claim), _quantity(reference)
    if claim_quantity and reference_quantity and claim_quantity.frame == reference_quantity.frame:
        if claim_quantity.bounds is None or reference_quantity.bounds is None:
            return None
        claim_low, claim_high = claim_quantity.bounds
        ref_low, ref_high = reference_quantity.bounds
        if ref_high < claim_low or claim_high < ref_low:
            return "contradicted", "The same policy has incompatible quantities or bounds."
        if claim_low <= ref_low and ref_high <= claim_high:
            return "supported", "The reference value or bound implies the claim."
        return "unsupported", "The reference bound does not establish the claimed value or bound."
    return None


def verify(claim: str, candidates: list[Evidence]) -> tuple[str, list[Evidence], str]:
    """Consider all candidates so matching support and conflict can both surface."""
    normalized = _normalize(claim)
    matches: dict[str, tuple[Evidence, str]] = {}
    for candidate in candidates:
        if candidate.text.endswith(("?", ":")):
            continue
        comparison = _compare(normalized, _normalize(candidate.text))
        if comparison:
            verdict, explanation = comparison
            matches.setdefault(verdict, (candidate, explanation))

    if "supported" in matches and "contradicted" in matches:
        return (
            "unsupported",
            [matches[key][0] for key in ("supported", "contradicted")],
            "The reference contains both supporting and conflicting statements.",
        )
    for verdict in ("supported", "contradicted", "unsupported"):
        if verdict in matches:
            evidence, explanation = matches[verdict]
            return verdict, [evidence], explanation
    context = next((candidate for candidate in candidates if related(claim, candidate)), None)
    return (
        "unsupported",
        [context] if context else [],
        "No reference passage establishes or explicitly contradicts this claim.",
    )
