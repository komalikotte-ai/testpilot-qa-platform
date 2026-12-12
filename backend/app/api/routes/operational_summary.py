from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestCase, TestResult, TestRun, TestSuite, TestSuiteArchive

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/operational-summary")
def operational_summary(
    days: int = Query(default=7, ge=1, le=90),
    db: Session = Depends(get_db),
):
    """Return a compact dashboard snapshot for active inventory and recent execution."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    active_suite_filter = ~select(TestSuiteArchive.suite_id).where(
        TestSuiteArchive.suite_id == TestSuite.id
    ).exists()

    active_suite_count = db.scalar(
        select(func.count(TestSuite.id)).where(active_suite_filter)
    ) or 0
    active_case_count = db.scalar(
        select(func.count(TestCase.id))
        .join(TestSuite, TestSuite.id == TestCase.suite_id)
        .where(active_suite_filter)
    ) or 0
    tested_case_ids = (
        select(func.distinct(TestResult.case_id))
        .join(TestCase, TestCase.id == TestResult.case_id)
        .join(TestSuite, TestSuite.id == TestCase.suite_id)
        .where(active_suite_filter)
    )
    tested_case_count = db.scalar(select(func.count()).select_from(tested_case_ids.subquery())) or 0

    recent_runs = db.scalars(
        select(TestRun)
        .join(TestSuite, TestSuite.id == TestRun.suite_id)
        .where(
            active_suite_filter,
            TestRun.started_at >= cutoff,
            TestRun.status != "running",
        )
        .order_by(TestRun.started_at.desc(), TestRun.id.desc())
    ).all()
    passed_checks = sum(run.passed for run in recent_runs)
    failed_checks = sum(run.failed for run in recent_runs)
    checks = passed_checks + failed_checks
    recent_failures = db.scalar(
        select(func.count(TestResult.id))
        .join(TestRun, TestRun.id == TestResult.run_id)
        .join(TestSuite, TestSuite.id == TestRun.suite_id)
        .where(
            active_suite_filter,
            TestRun.started_at >= cutoff,
            TestResult.status == "failed",
        )
    ) or 0
    latest_run = recent_runs[0].started_at if recent_runs else None

    return {
        "window_days": days,
        "generated_at": datetime.now(timezone.utc),
        "inventory": {
            "active_suites": active_suite_count,
            "active_cases": active_case_count,
            "tested_cases": tested_case_count,
            "untested_cases": max(0, active_case_count - tested_case_count),
            "coverage_percent": round(tested_case_count / active_case_count * 100, 2) if active_case_count else 0,
        },
        "recent_execution": {
            "runs": len(recent_runs),
            "passed_checks": passed_checks,
            "failed_checks": failed_checks,
            "pass_rate_percent": round(passed_checks / checks * 100, 2) if checks else 0,
            "failed_results": recent_failures,
            "latest_run_at": latest_run,
        },
    }
