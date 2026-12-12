from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestResult, TestRun, TestSuite

router = APIRouter(prefix="/api/v1/operations", tags=["Operations"])


@router.get("/retention-preview")
def run_retention_preview(
    older_than_days: int = Query(default=90, ge=30, le=3650),
    db: Session = Depends(get_db),
):
    """Preview old completed run/result volume without deleting or mutating records."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=older_than_days)
    old_runs = (
        select(TestRun.id, TestRun.suite_id)
        .where(TestRun.started_at < cutoff, TestRun.status != "running")
        .subquery()
    )
    run_count = db.scalar(select(func.count()).select_from(old_runs)) or 0
    result_count = db.scalar(
        select(func.count(TestResult.id))
        .join(old_runs, TestResult.run_id == old_runs.c.id)
    ) or 0
    grouped = db.execute(
        select(
            old_runs.c.suite_id,
            TestSuite.name,
            func.count(func.distinct(old_runs.c.id)).label("run_count"),
            func.count(TestResult.id).label("result_count"),
        )
        .join(TestSuite, TestSuite.id == old_runs.c.suite_id)
        .outerjoin(TestResult, TestResult.run_id == old_runs.c.id)
        .group_by(old_runs.c.suite_id, TestSuite.name)
        .order_by(TestSuite.name.asc())
    ).all()
    return {
        "cutoff": cutoff,
        "older_than_days": older_than_days,
        "deletion_performed": False,
        "summary": {"eligible_runs": run_count, "eligible_results": result_count},
        "suites": [
            {
                "suite_id": row.suite_id,
                "suite_name": row.name,
                "eligible_runs": row.run_count,
                "eligible_results": row.result_count,
            }
            for row in grouped
        ],
    }
