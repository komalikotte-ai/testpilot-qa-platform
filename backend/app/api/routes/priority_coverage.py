from collections import defaultdict

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestCase, TestResult, TestSuite, TestSuiteArchive

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/priority-coverage")
def priority_coverage(
    suite_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
):
    """Show execution coverage and untested backlog grouped by case priority."""
    query = (
        select(TestCase)
        .join(TestSuite, TestSuite.id == TestCase.suite_id)
        .where(
            ~select(TestSuiteArchive.suite_id)
            .where(TestSuiteArchive.suite_id == TestSuite.id)
            .exists()
        )
        .order_by(TestCase.priority_record.has(), TestCase.name.asc())
    )
    if suite_id is not None:
        query = query.where(TestCase.suite_id == suite_id)

    grouped = defaultdict(lambda: {"priority": "normal", "total_cases": 0, "tested_cases": 0, "untested_cases": 0})
    for case in db.scalars(query).all():
        priority = case.priority
        item = grouped[priority]
        item["priority"] = priority
        item["total_cases"] += 1
        has_result = db.scalar(
            select(TestResult.id).where(TestResult.case_id == case.id).limit(1)
        ) is not None
        item["tested_cases" if has_result else "untested_cases"] += 1

    priority_order = {"critical": 0, "high": 1, "normal": 2, "low": 3}
    items = []
    for priority, item in grouped.items():
        total = item["total_cases"]
        items.append({
            **item,
            "coverage_percent": round(item["tested_cases"] / total * 100, 2) if total else 0,
        })
    items.sort(key=lambda item: priority_order.get(item["priority"], 99))
    total_cases = sum(item["total_cases"] for item in items)
    tested = sum(item["tested_cases"] for item in items)
    return {
        "suite_id": suite_id,
        "summary": {
            "total_cases": total_cases,
            "tested_cases": tested,
            "untested_cases": total_cases - tested,
            "coverage_percent": round(tested / total_cases * 100, 2) if total_cases else 0,
        },
        "priorities": items,
    }
