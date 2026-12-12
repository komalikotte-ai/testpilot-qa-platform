from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestRun, TestSuite, TestSuiteArchive

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/suite-period-comparison")
def suite_period_comparison(
    period_days: int = Query(default=14, ge=1, le=90),
    db: Session = Depends(get_db),
):
    """Compare each active suite's pass rate in adjacent equal-length periods."""
    now = datetime.now(timezone.utc)
    current_start = now - timedelta(days=period_days)
    previous_start = current_start - timedelta(days=period_days)
    suites = db.scalars(
        select(TestSuite)
        .where(
            ~select(TestSuiteArchive.suite_id)
            .where(TestSuiteArchive.suite_id == TestSuite.id)
            .exists()
        )
        .order_by(TestSuite.name.asc())
    ).all()
    runs = db.scalars(
        select(TestRun)
        .where(
            TestRun.started_at >= previous_start,
            TestRun.started_at < now,
            TestRun.status != "running",
        )
        .order_by(TestRun.started_at.asc())
    ).all()

    output = []
    for suite in suites:
        def in_window(run, start, end=None):
            run_time = run.started_at
            if run_time.tzinfo is None:
                run_time = run_time.replace(tzinfo=timezone.utc)
            return run.suite_id == suite.id and run_time >= start and (end is None or run_time < end)

        current = [run for run in runs if in_window(run, current_start)]
        previous = [run for run in runs if in_window(run, previous_start, current_start)]

        def metrics(items):
            passed = sum(run.passed for run in items)
            failed = sum(run.failed for run in items)
            total = passed + failed
            return {
                "runs": len(items),
                "passed_checks": passed,
                "failed_checks": failed,
                "pass_rate_percent": round(passed / total * 100, 2) if total else None,
            }

        current_metrics = metrics(current)
        previous_metrics = metrics(previous)
        if current_metrics["pass_rate_percent"] is None:
            change = None
            trend = "no_current_data"
        elif previous_metrics["pass_rate_percent"] is None:
            change = None
            trend = "new_baseline"
        else:
            change = round(current_metrics["pass_rate_percent"] - previous_metrics["pass_rate_percent"], 2)
            trend = "improving" if change > 1 else "regressing" if change < -1 else "stable"

        output.append({
            "suite_id": suite.id,
            "suite_name": suite.name,
            "current_period": current_metrics,
            "previous_period": previous_metrics,
            "pass_rate_change_points": change,
            "trend": trend,
        })

    return {
        "period_days": period_days,
        "current_period_start": current_start,
        "previous_period_start": previous_start,
        "evaluated_at": now,
        "summary": {
            "suites": len(output),
            "improving": sum(item["trend"] == "improving" for item in output),
            "regressing": sum(item["trend"] == "regressing" for item in output),
            "stable": sum(item["trend"] == "stable" for item in output),
            "without_current_data": sum(item["trend"] == "no_current_data" for item in output),
        },
        "items": output,
    }
