import csv
from datetime import datetime, timezone
from io import StringIO

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestRun, TestSuite, TestSuiteArchive

router = APIRouter(prefix="/api/v1/quality-gates", tags=["Quality Gates"])


@router.get("/suites")
def evaluate_suite_quality_gates(
    min_runs: int = Query(default=3, ge=1, le=100),
    max_failure_rate: float = Query(default=0, ge=0, le=100),
    recent_runs: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Evaluate recent completed runs against a configurable failure-rate policy."""
    suites = db.scalars(
        select(TestSuite)
        .where(
            ~select(TestSuiteArchive.suite_id)
            .where(TestSuiteArchive.suite_id == TestSuite.id)
            .exists()
        )
        .order_by(TestSuite.name.asc(), TestSuite.id.asc())
    ).all()

    evaluated = []
    for suite in suites:
        runs = db.scalars(
            select(TestRun)
            .where(TestRun.suite_id == suite.id, TestRun.status != "running")
            .order_by(TestRun.started_at.desc(), TestRun.id.desc())
            .limit(recent_runs)
        ).all()

        passed_checks = sum(run.passed for run in runs)
        failed_checks = sum(run.failed for run in runs)
        total_checks = passed_checks + failed_checks
        failure_rate = round(failed_checks / total_checks * 100, 2) if total_checks else 0.0

        reasons = []
        if len(runs) < min_runs:
            reasons.append("insufficient_completed_runs")
        if failure_rate > max_failure_rate:
            reasons.append("failure_rate_exceeded")

        evaluated.append({
            "suite_id": suite.id,
            "suite_name": suite.name,
            "passed": not reasons,
            "sample_runs": len(runs),
            "required_runs": min_runs,
            "recent_runs_limit": recent_runs,
            "passed_checks": passed_checks,
            "failed_checks": failed_checks,
            "total_checks": total_checks,
            "failure_rate_percent": failure_rate,
            "maximum_failure_rate_percent": max_failure_rate,
            "reasons": reasons,
        })

    passing = sum(1 for item in evaluated if item["passed"])
    return {
        "evaluated_at": datetime.now(timezone.utc),
        "policy": {
            "minimum_completed_runs": min_runs,
            "maximum_failure_rate_percent": max_failure_rate,
            "recent_runs_per_suite": recent_runs,
        },
        "summary": {
            "total_suites": len(evaluated),
            "passing_suites": passing,
            "failing_suites": len(evaluated) - passing,
            "passed": bool(evaluated) and passing == len(evaluated),
        },
        "suites": evaluated,
    }


@router.get("/suites/export.csv")
def export_suite_quality_gates(
    min_runs: int = Query(default=3, ge=1, le=100),
    max_failure_rate: float = Query(default=0, ge=0, le=100),
    recent_runs: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Download the current quality-gate evaluation as a flat CSV report."""
    report = evaluate_suite_quality_gates(
        min_runs=min_runs,
        max_failure_rate=max_failure_rate,
        recent_runs=recent_runs,
        db=db,
    )
    buffer = StringIO()
    columns = [
        "suite_id", "suite_name", "passed", "sample_runs", "required_runs",
        "passed_checks", "failed_checks", "total_checks", "failure_rate_percent",
        "maximum_failure_rate_percent", "reasons",
    ]
    writer = csv.DictWriter(buffer, fieldnames=columns)
    writer.writeheader()
    for suite in report["suites"]:
        row = {key: suite.get(key) for key in columns}
        row["reasons"] = ";".join(suite["reasons"])
        writer.writerow(row)
    buffer.seek(0)
    filename = f"testpilot-quality-gates-{datetime.now(timezone.utc).date().isoformat()}.csv"
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
