from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.entities import TestSuite, TestCase, TestRun

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/summary")
def dashboard_summary(db: Session = Depends(get_db)):
    total_suites = db.scalar(select(func.count()).select_from(TestSuite)) or 0
    total_cases = db.scalar(select(func.count()).select_from(TestCase)) or 0
    total_runs = db.scalar(select(func.count()).select_from(TestRun)) or 0
    passed_checks = db.scalar(select(func.coalesce(func.sum(TestRun.passed), 0))) or 0
    failed_checks = db.scalar(select(func.coalesce(func.sum(TestRun.failed), 0))) or 0
    completed_checks = passed_checks + failed_checks
    pass_rate = round((passed_checks / completed_checks) * 100, 2) if completed_checks else 0
    return {
        "total_suites": total_suites,
        "total_cases": total_cases,
        "total_runs": total_runs,
        "passed_checks": passed_checks,
        "failed_checks": failed_checks,
        "pass_rate": pass_rate,
    }


@router.get("/suites")
def suite_analytics(db: Session = Depends(get_db)):
    suites = db.scalars(select(TestSuite).order_by(TestSuite.name)).all()
    rows = []
    for suite in suites:
        total_cases = db.scalar(
            select(func.count()).select_from(TestCase).where(TestCase.suite_id == suite.id)
        ) or 0
        total_runs = db.scalar(
            select(func.count()).select_from(TestRun).where(TestRun.suite_id == suite.id)
        ) or 0
        passed = db.scalar(
            select(func.coalesce(func.sum(TestRun.passed), 0)).where(TestRun.suite_id == suite.id)
        ) or 0
        failed = db.scalar(
            select(func.coalesce(func.sum(TestRun.failed), 0)).where(TestRun.suite_id == suite.id)
        ) or 0
        checks = passed + failed
        rows.append({
            "suite_id": suite.id,
            "suite_name": suite.name,
            "total_cases": total_cases,
            "total_runs": total_runs,
            "passed_checks": passed,
            "failed_checks": failed,
            "pass_rate": round(passed / checks * 100, 2) if checks else 0,
        })
    return rows


@router.get("/trend")
def execution_trend(
    days: int = Query(default=14, ge=1, le=90),
    db: Session = Depends(get_db),
):
    today = datetime.now(timezone.utc).date()
    start_day = today - timedelta(days=days - 1)
    runs = db.scalars(
        select(TestRun).where(TestRun.started_at >= datetime.combine(
            start_day, datetime.min.time(), tzinfo=timezone.utc
        )).order_by(TestRun.started_at)
    ).all()
    daily = {}
    for offset in range(days):
        day = start_day + timedelta(days=offset)
        daily[day.isoformat()] = {"date": day.isoformat(), "runs": 0, "passed_checks": 0, "failed_checks": 0}
    for run in runs:
        day_key = run.started_at.date().isoformat()
        if day_key in daily:
            daily[day_key]["runs"] += 1
            daily[day_key]["passed_checks"] += run.passed
            daily[day_key]["failed_checks"] += run.failed
    for item in daily.values():
        checks = item["passed_checks"] + item["failed_checks"]
        item["pass_rate"] = round(item["passed_checks"] / checks * 100, 2) if checks else 0
    return list(daily.values())
