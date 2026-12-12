from math import ceil
from statistics import median

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestRun, TestResult, TestSuite, TestSuiteArchive

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/duration-budgets")
def suite_duration_budgets(
    budget_ms: int = Query(default=30000, ge=1, le=600000),
    runs_per_suite: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Compare recent completed suite durations with a caller-supplied time budget."""
    suites = db.scalars(
        select(TestSuite)
        .where(
            ~select(TestSuiteArchive.suite_id)
            .where(TestSuiteArchive.suite_id == TestSuite.id)
            .exists()
        )
        .order_by(TestSuite.name.asc(), TestSuite.id.asc())
    ).all()

    output = []
    for suite in suites:
        rows = db.execute(
            select(
                TestRun.id,
                TestRun.started_at,
                func.coalesce(func.sum(TestResult.duration_ms), 0).label("duration_ms"),
            )
            .outerjoin(TestResult, TestResult.run_id == TestRun.id)
            .where(TestRun.suite_id == suite.id, TestRun.status != "running")
            .group_by(TestRun.id, TestRun.started_at)
            .order_by(TestRun.started_at.desc(), TestRun.id.desc())
            .limit(runs_per_suite)
        ).all()

        durations = [max(0, int(row.duration_ms or 0)) for row in rows]
        ordered = sorted(durations)
        p95_index = max(0, ceil(0.95 * len(ordered)) - 1) if ordered else 0
        overruns = sum(value > budget_ms for value in durations)
        output.append({
            "suite_id": suite.id,
            "suite_name": suite.name,
            "sample_runs": len(durations),
            "budget_ms": budget_ms,
            "p50_duration_ms": round(median(durations), 2) if durations else None,
            "p95_duration_ms": ordered[p95_index] if ordered else None,
            "maximum_duration_ms": max(durations) if ordered else None,
            "budget_overruns": overruns,
            "budget_overrun_rate_percent": round(overruns / len(durations) * 100, 2) if durations else 0,
            "within_budget": bool(durations) and overruns == 0,
        })

    measured = [item for item in output if item["sample_runs"]]
    return {
        "policy": {"budget_ms": budget_ms, "runs_per_suite": runs_per_suite},
        "summary": {
            "total_suites": len(output),
            "suites_with_samples": len(measured),
            "within_budget": sum(item["within_budget"] for item in measured),
            "over_budget": sum(not item["within_budget"] for item in measured),
        },
        "suites": output,
    }
