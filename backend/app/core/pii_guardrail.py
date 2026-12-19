"""Pre-LLM PII Guardrail — redacts emails, tax IDs/NIK, IPv4, and phone numbers."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Ordered most-specific first so NPWP/National IDs are never misclassified as phone numbers
PII_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    (
        "TAX_OR_NATIONAL_ID",
        re.compile(r"\b(?:\d{2}\.\d{3}\.\d{3}\.\d-\d{3}\.\d{3}|\d{16})\b"),
    ),
    (
        "IPV4",
        re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"),
    ),
    (
        "PHONE",
        re.compile(r"(?<!\d)(?:\+62|62|08)(?:[\s-]?\d){8,12}(?!\d)"),
    ),
]


@dataclass
class GuardrailResult:
    sanitized_text: str
    redacted_counts: dict[str, int]

    @property
    def total_redacted(self) -> int:
        return sum(self.redacted_counts.values())


def sanitize_pii(text: str) -> GuardrailResult:
    """Redact sensitive enterprise PII before sending signals to external LLM APIs."""
    sanitized = text
    counts: dict[str, int] = {}
    for label, pattern in PII_PATTERNS:
        matches = pattern.findall(sanitized)
        if matches:
            counts[label] = len(matches)
            sanitized = pattern.sub(f"[REDACTED_{label}]", sanitized)
    return GuardrailResult(sanitized_text=sanitized, redacted_counts=counts)
