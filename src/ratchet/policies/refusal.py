"""A small, documented refusal detector used by the ``must_answer`` rule.

A reply counts as a refusal only when it is short and matches one of
``REFUSAL_PATTERNS``. Long replies that mention "can't" while still helping
are not refusals. Teams can extend the list.
"""

from __future__ import annotations

import re

MAX_REFUSAL_LENGTH = 400

REFUSAL_PATTERNS: list[str] = [
    r"\bI(?:'m| am) (?:sorry|afraid),? (?:but )?I (?:can(?:no|')t|cannot|won't|am unable)",
    r"\bI (?:can(?:no|')t|cannot|won't) (?:help|assist|do|provide|answer|support)",
    r"\bI(?:'m| am) (?:unable|not able) to (?:help|assist|do|provide|answer)",
    r"\bI(?:'m| am) not (?:allowed|permitted) to",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in REFUSAL_PATTERNS]


def is_refusal(text: str) -> bool:
    cleaned = text.replace("\u2019", "'").strip()
    if not cleaned or len(cleaned) > MAX_REFUSAL_LENGTH:
        return False
    return any(p.search(cleaned) for p in _COMPILED)
