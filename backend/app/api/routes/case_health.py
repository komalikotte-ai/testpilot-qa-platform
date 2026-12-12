"""Test-case freshness analytics for identifying stale and never-run coverage."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestCase, TestResult, TestRun, TestSuite

router = APIRouter(prefix="/api/v1/analytics", tags=["Case health"])


@router.get("/case-freshness")
def case_execution_freshness(
    stale_after_days: int = Query(default=30, ge=1, le=365),
    suite_id: int | None = Query(default=None, ge=1),
    include_fresh: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """List cases that have never run or have not run within the requested window."""
    query = (
        select(
            TestCase.id.label("case_id"),
            TestCase.suite_id,
            TestSuite.name.label("suite_name"),
            TestCase.name.label("case_name"),
            TestCase.target_path,
            func.max(TestRun.started_at).label("last_executed_at"),
            func.count(TestResult.id).label("execution_count"),
        )
        .join(TestSuite, TestSuite.id == TestCase.suite_id)
        .outerjoin(TestResult, TestResult.case_id == TestCase.id)
        .outerjoin(TestRun, TestRun.id == TestResult.run_id)
        .group_by(
            TestCase.id,
            TestCase.suite_id,
            TestSuite.name,
            TestCase.name,
            TestCase.target_path,
        )
        .order_by(TestSuite.name.asc(), TestCase.name.asc())
    )
    if suite_id is not None:
        query = query.where(TestCase.suite_id == suite_id)

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=stale_after_days)
    items = []
    for row in db.execute(query).all():
        last_run = row.last_executed_at
        if last_run is not None and last_run.tzinfo is None:
            last_run = last_run.replace(tzinfo=timezone.utc)
        never_executed = last_run is None
        stale = never_executed or last_run < cutoff
        if not include_fresh and not stale:
            continue
        items.append({
            "case_id": row.case_id,
            "suite_id": row.suite_id,
            "suite_name": row.suite_name,
            "case_name": row.case_name,
            "target_path": row.target_path,
            "execution_count": row.execution_count,
            "last_executed_at": last_run,
            "never_executed": never_executed,
            "stale": stale,
            "days_since_last_execution": (
                None if never_executed else max(0, (now - last_run).days)
            ),
        })

    items.sort(
        key=lambda item: (
            not item["never_executed"],
            item["last_executed_at"] or datetime.min.replace(tzinfo=timezone.utc),
            item["suite_name"].casefold(),
            item["case_name"].casefold(),
        )
    )
    return {
        "suite_id": suite_id,
        "stale_after_days": stale_after_days,
        "include_fresh": include_fresh,
        "total_cases": len(items),
        "never_executed": sum(item["never_executed"] for item in items),
        "stale_cases": sum(item["stale"] for item in items),
        "items": items[:limit],
    }
