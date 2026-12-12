from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import re

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestResult, TestRun

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


def _normalize_failure(message: str) -> str:
    value = re.sub(r"https?://\S+", "<url>", message, flags=re.IGNORECASE)
    value = re.sub(r"\b[0-9a-f]{8}-[0-9a-f-]{27,}\b", "<id>", value, flags=re.IGNORECASE)
    value = re.sub(r"\b\d+\b", "<n>", value)
    return re.sub(r"\s+", " ", value).strip().lower()


@router.get("/failure-digest")
def failure_digest(
    days: int = Query(default=30, ge=1, le=365),
    minimum_occurrences: int = Query(default=2, ge=1, le=1000),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Summarize recurring failure fingerprints within a bounded lookback window."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.execute(
        select(
            TestResult.case_id,
            TestResult.case_name,
            TestResult.error_message,
            TestRun.id.label("run_id"),
            TestRun.started_at,
        )
        .join(TestRun, TestRun.id == TestResult.run_id)
        .where(TestResult.status == "failed", TestRun.started_at >= cutoff)
        .order_by(TestRun.started_at.asc(), TestRun.id.asc())
    ).all()

    grouped = {}
    for row in rows:
        sample = (row.error_message or "Unspecified test failure").strip()[:500]
        normalized = _normalize_failure(sample)
        fingerprint = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
        item = grouped.setdefault(fingerprint, {
            "fingerprint": fingerprint,
            "normalized_message": normalized,
            "sample_message": sample,
            "occurrences": 0,
            "case_ids": set(),
            "case_names": set(),
            "run_ids": set(),
            "first_seen_at": row.started_at,
            "last_seen_at": row.started_at,
        })
        item["occurrences"] += 1
        item["case_ids"].add(row.case_id)
        item["case_names"].add(row.case_name)
        item["run_ids"].add(row.run_id)
        if row.started_at < item["first_seen_at"]:
            item["first_seen_at"] = row.started_at
        if row.started_at > item["last_seen_at"]:
            item["last_seen_at"] = row.started_at

    items = []
    for item in grouped.values():
        if item["occurrences"] < minimum_occurrences:
            continue
        items.append({
            "fingerprint": item["fingerprint"],
            "normalized_message": item["normalized_message"],
            "sample_message": item["sample_message"],
            "occurrences": item["occurrences"],
            "affected_cases": len(item["case_ids"]),
            "affected_runs": len(item["run_ids"]),
            "case_names": sorted(item["case_names"]),
            "first_seen_at": item["first_seen_at"],
            "last_seen_at": item["last_seen_at"],
        })
    items.sort(key=lambda item: (-item["occurrences"], item["last_seen_at"]))
    return {
        "window_days": days,
        "cutoff": cutoff,
        "minimum_occurrences": minimum_occurrences,
        "total_fingerprints": len(items),
        "items": items[:limit],
    }
