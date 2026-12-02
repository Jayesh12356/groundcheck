"""Pragmatic sentence and bullet extraction for plain-text answers."""

import re

_BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_CLAUSE = re.compile(
    r"(?:;\s+|,?\s+and\s+)(?=(?:the\s+)?[\w-]+(?:\s+[\w-]+){0,3}\s+"
    r"(?:is|are|was|were|can|cannot|must|will|has|have)\b)",
    re.IGNORECASE,
)
_SCOPE = re.compile(
    r"\b(?:if|unless|when|once|before|after|until|except|provided|because|or|only)\b",
    re.IGNORECASE,
)
_ABBREVIATION = re.compile(r"\b(?:e\.g|i\.e|etc|mr|ms|dr|vs)\.$", re.IGNORECASE)


def passages(text: str) -> list[str]:
    """Split text into nonempty passages, preserving their display text."""
    entries: list[tuple[str, list[str]]] = []
    heading = ""
    heading_pending = False
    for block in re.split(r"\n\s*\n", text):
        lines: list[str] = []
        context = ""
        for line in block.splitlines():
            if not line.strip():
                continue
            bullet = _BULLET.match(line)
            if bullet or line.rstrip().endswith(":"):
                entries.append((context, lines))
                lines = []
                context = heading if bullet else ""
            if bullet:
                lines.append(line[bullet.end():].strip())
                heading_pending = False
            elif line.rstrip().endswith(":"):
                heading = line.strip()
                heading_pending = True
                entries.append(("", [heading]))
            else:
                if not lines:
                    # A heading can introduce prose as well as a list.
                    if heading_pending:
                        context = heading
                    else:
                        heading = ""
                    heading_pending = False
                lines.append(line.strip())
        entries.append((context, lines))
    return [
        f"{context} {sentence}".strip()
        for context, lines in entries
        for sentence in _sentences(" ".join(lines))
    ]


def _sentences(block: str) -> list[str]:
    sentences = []
    pending = ""
    for part in _SENTENCE.split(block.strip()):
        pending = f"{pending} {part}".strip()
        if _ABBREVIATION.search(pending):
            continue
        if pending:
            sentences.append(pending)
        pending = ""
    if pending:
        sentences.append(pending)
    return sentences


def extract_claims(answer: str) -> list[str]:
    """Keep statements and split a narrow class of coordinated clauses."""
    claims = []
    for passage in passages(answer):
        if passage.endswith(("?", ":")):
            continue
        parts = [passage] if ":" in passage or _SCOPE.search(passage) else _CLAUSE.split(passage)
        claims.extend(part.strip() for part in parts if any(c.isalnum() for c in part))
    return claims
