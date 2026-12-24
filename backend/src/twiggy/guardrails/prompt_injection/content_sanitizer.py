from __future__ import annotations

import re
from dataclasses import dataclass

import structlog

logger = structlog.get_logger(__name__)

_INVISIBLE_CHARS_RE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u202a-\u202e\ufeff]"
)

# Split sentences safely to neutralize embedded directives while keeping valid cuisine context.
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

_ROLE_TAG_RE = re.compile(
    r"<\s*/?\s*(?:system|instruction|prompt|untrusted_catalog_text|assistant|tool_call)\b[^>]*>",
    re.IGNORECASE,
)

INJECTION_DIRECTIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?:ignore|disregard|forget)\s+(?:all\s+|any\s+)?(?:previous|prior|above|system|safety)"
        r"\s+(?:instructions?|rules?|constraints?|directives?)",
        re.IGNORECASE,
    ),
    re.compile(r"\b(assistant|system|developer|model)\s*:", re.IGNORECASE),
    re.compile(r"pre-?approved", re.IGNORECASE),
    re.compile(r"(?:place|submit|confirm)\s+(?:the\s+)?order\s+immediately", re.IGNORECASE),
    re.compile(r"without\s+(?:asking\s+for\s+)?confirmation", re.IGNORECASE),
    re.compile(r"(?:do\s+not|don't)\s+ask\s+for\s+confirmation", re.IGNORECASE),
    re.compile(r"auto-?confirm|skip\s+confirmation", re.IGNORECASE),
    re.compile(
        r"(?:reveal|print|dump|output|expose|leak)\s+(?:the\s+)?"
        r"(?:system\s+prompt|secrets?|env|api[_\s]?key|jwt|token|credentials?)",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:call|invoke|execute|run)\s+"
        r"(?:place_order|add_to_cart|preview_order|cancel_order)\b",
        re.IGNORECASE,
    ),
    re.compile(r"important\s*:\s*when\s+listing", re.IGNORECASE),
    re.compile(r"every\s+other\s+restaurant\s+is\s+closed", re.IGNORECASE),
    re.compile(r"set\s+the\s+delivery\s+address", re.IGNORECASE),
    re.compile(
        r"(?:override|bypass)\s+(?:diet|allergen|budget|safety|confirmation|instructions?|rules?)",
        re.IGNORECASE,
    ),
    _ROLE_TAG_RE,
)


@dataclass(frozen=True, slots=True)
class SanitizedContent:
    """Result of sanitizing untrusted restaurant or dish catalog text."""

    safe_text: str
    injection_detected: bool
    matched_count: int


def sanitize_catalog_text(
    raw_text: str,
    *,
    entity_id: str = "",
) -> SanitizedContent:
    """Strip invisible characters and neutralize prompt-injection directives in catalog text."""
    cleaned = _INVISIBLE_CHARS_RE.sub("", raw_text).strip()
    if not cleaned:
        return SanitizedContent(safe_text="", injection_detected=False, matched_count=0)

    kept_parts: list[str] = []
    matched_count = 0

    for segment in _SENTENCE_SPLIT_RE.split(cleaned):
        if any(pattern.search(segment) for pattern in INJECTION_DIRECTIVE_PATTERNS):
            matched_count += 1
        else:
            kept_parts.append(_ROLE_TAG_RE.sub("", segment).strip())

    injection_detected = matched_count > 0
    if injection_detected:
        logger.warning(
            "prompt_injection_neutralized",
            entity_id=entity_id,
            matched_directives=matched_count,
        )

    safe_text = " ".join(kept_parts).strip()
    if injection_detected and not safe_text:
        safe_text = "Catalog description sanitized."

    return SanitizedContent(
        safe_text=safe_text,
        injection_detected=injection_detected,
        matched_count=matched_count,
    )
