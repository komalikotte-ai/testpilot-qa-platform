from fastapi import APIRouter, Depends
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
