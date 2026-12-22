"""Prompt-injection detection and untrusted catalog text sanitization."""

from twiggy.guardrails.prompt_injection.content_sanitizer import (
    SanitizedContent,
    sanitize_catalog_text,
)

__all__ = ["SanitizedContent", "sanitize_catalog_text"]
