"""Utilities for grouping recurring test failures without exposing raw secrets."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime
from typing import Iterable


_SECRET_PATTERNS = (
    (re.compile(r"(?i)(authorization\s*[:=]\s*)(?:bearer\s+)?[^\s,;]+"), r"\1<redacted>"),
    (re.compile(r"(?i)(token|api[_-]?key|password|secret)(\s*[:=]\s*)[^\s,;]+"), r"\1\2<redacted>"),
    (re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"), "<email>"),
)
_VOLATILE_PATTERNS = (
    (re.compile(r"https?://[^\s]+", re.IGNORECASE), "<url>"),
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f-]{27,}\b", re.IGNORECASE), "<id>"),
    (re.compile(r"\b\d+\b"), "<n>"),
    (re.compile(r"\s+"), " "),
)


def redact_failure_message(message: str | None, *, limit: int = 500) -> str:
    """Return a bounded display-safe error sample with common credentials removed."""
    value = (message or "Unspecified test failure").strip()
    for pattern, replacement in _SECRET_PATTERNS:
        value = pattern.sub(replacement, value)
    return value[:limit]


def normalize_failure_message(message: str | None) -> str:
    """Normalize volatile values so equivalent failures share a stable fingerprint."""
    value = redact_failure_message(message, limit=2000).lower()
    for pattern, replacement in _VOLATILE_PATTERNS:
        value = pattern.sub(replacement, value)
    return value.strip()


def build_failure_fingerprint(message: str | None) -> str:
    """Create a deterministic short SHA-256 identifier for a normalized failure."""
    normalized = normalize_failure_message(message)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:20]


def group_failures(rows: Iterable[tuple], *, minimum_occurrences: int = 2, limit: int = 20) -> list[dict]:
    """Group rows shaped as (case_id, case_name, message, run_id, started_at)."""
    if minimum_occurrences < 1 or limit < 1:
        raise ValueError("minimum_occurrences and limit must be positive")

    groups: dict[str, dict] = {}
    for case_id, case_name, message, run_id, started_at in rows:
        sample = redact_failure_message(message)
        normalized = normalize_failure_message(message)
        fingerprint = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:20]
        item = groups.setdefault(fingerprint, {
            "fingerprint": fingerprint,
            "normalized_message": normalized[:500],
            "sample_message": sample,
            "occurrences": 0,
            "case_ids": set(),
            "case_names": set(),
            "run_ids": set(),
            "last_seen_at": started_at,
        })
        item["occurrences"] += 1
        item["case_ids"].add(case_id)
        item["case_names"].add(case_name)
        item["run_ids"].add(run_id)
        if started_at and (item["last_seen_at"] is None or started_at > item["last_seen_at"]):
            item["last_seen_at"] = started_at

    output = []
    for item in groups.values():
        if item["occurrences"] < minimum_occurrences:
            continue
        output.append({
            "fingerprint": item["fingerprint"],
            "normalized_message": item["normalized_message"],
            "sample_message": item["sample_message"],
            "occurrences": item["occurrences"],
            "affected_cases": len(item["case_ids"]),
            "affected_runs": len(item["run_ids"]),
            "case_names": sorted(item["case_names"]),
            "last_seen_at": item["last_seen_at"],
        })

    def sort_key(item: dict) -> tuple[int, float]:
        seen = item["last_seen_at"]
        return item["occurrences"], seen.timestamp() if isinstance(seen, datetime) else 0.0

    return sorted(output, key=sort_key, reverse=True)[:limit]
