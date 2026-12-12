from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestCase, TestCaseOwner, TestResult, TestRun, TestSuiteArchive

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/owner-workload")
def case_owner_workload(
    days: int = Query(default=30, ge=1, le=365),
    suite_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
):
    """Summarize assigned case workload and recent failure burden by owner."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    query = (
        select(TestCaseOwner, TestCase)
        .join(TestCase, TestCase.id == TestCaseOwner.case_id)
        .where(
            ~select(TestSuiteArchive.suite_id)
            .where(TestSuiteArchive.suite_id == TestCase.suite_id)
            .exists()
        )
        .order_by(TestCaseOwner.owner.asc(), TestCase.name.asc())
    )
    if suite_id is not None:
        query = query.where(TestCase.suite_id == suite_id)

    grouped = defaultdict(lambda: {
        "owner": "",
        "assigned_cases": 0,
        "untested_cases": 0,
        "cases_with_recent_failures": 0,
        "recent_failed_results": 0,
        "case_names": [],
    })
    for assignment, case in db.execute(query).all():
        item = grouped[assignment.owner]
        item["owner"] = assignment.owner
        item["assigned_cases"] += 1
        item["case_names"].append(case.name)
        has_history = db.scalar(
            select(TestResult.id).where(TestResult.case_id == case.id).limit(1)
        ) is not None
        if not has_history:
            item["untested_cases"] += 1

        failures = db.scalar(
            select(TestResult.id)
            .join(TestRun, TestRun.id == TestResult.run_id)
            .where(
                TestResult.case_id == case.id,
                TestResult.status == "failed",
                TestRun.started_at >= cutoff,
            )
        )
        if failures is not None:
            item["cases_with_recent_failures"] += 1
        item["recent_failed_results"] += db.scalar(
            select(func.count(TestResult.id))
            .join(TestRun, TestRun.id == TestResult.run_id)
            .where(
                TestResult.case_id == case.id,
                TestResult.status == "failed",
                TestRun.started_at >= cutoff,
            )
        ) or 0

    items = sorted(grouped.values(), key=lambda item: (-item["cases_with_recent_failures"], -item["assigned_cases"], item["owner"].lower()))
    return {
        "window_days": days,
        "suite_id": suite_id,
        "summary": {
            "owners": len(items),
            "assigned_cases": sum(item["assigned_cases"] for item in items),
            "untested_cases": sum(item["untested_cases"] for item in items),
            "recent_failed_results": sum(item["recent_failed_results"] for item in items),
        },
        "owners": items,
    }
