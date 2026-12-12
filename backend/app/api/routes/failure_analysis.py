"""Failure fingerprint endpoints for identifying recurring QA failures."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestResult, TestRun
from app.services.failure_analysis import group_failures

router = APIRouter(prefix="/api/v1/analytics", tags=["Failure analysis"])


@router.get("/failure-fingerprints")
def failure_fingerprints(
    days: int = Query(default=30, ge=1, le=365),
    suite_id: int | None = Query(default=None, ge=1),
    minimum_occurrences: int = Query(default=2, ge=1, le=1000),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Return recurring failure groups, with optional suite and time-window filters.

    The query is deliberately bounded to the most recent 5,000 failed results so
    the analytics endpoint remains predictable on larger repositories.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    query = (
        select(
            TestResult.case_id,
            TestResult.case_name,
            TestResult.error_message,
            TestRun.id.label("run_id"),
            TestRun.started_at,
        )
        .join(TestRun, TestResult.run_id == TestRun.id)
        .where(TestResult.status == "failed", TestRun.started_at >= cutoff)
        .order_by(TestRun.started_at.desc(), TestResult.id.desc())
        .limit(5000)
    )
    if suite_id is not None:
        query = query.where(TestRun.suite_id == suite_id)

    rows = db.execute(query).all()
    return {
        "days": days,
        "suite_id": suite_id,
        "minimum_occurrences": minimum_occurrences,
        "scanned_failures": len(rows),
        "items": group_failures(
            rows,
            minimum_occurrences=minimum_occurrences,
            limit=limit,
        ),
    }
