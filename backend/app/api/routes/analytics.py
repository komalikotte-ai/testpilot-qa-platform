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
