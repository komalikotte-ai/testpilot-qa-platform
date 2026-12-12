from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestCase, TestRun, TestResult, TestSuite, TestSuiteArchive

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])

_PRIORITY_WEIGHT = {"critical": 25, "high": 18, "normal": 10, "low": 5}


@router.get("/case-risk")
def case_risk_prioritization(
    samples: int = Query(default=10, ge=1, le=100),
    stale_after_days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=100, ge=1, le=500),
    suite_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
):
    """Rank active test cases by observed failures, priority, and execution freshness."""
    suites_query = (
        select(TestSuite)
        .where(
            ~select(TestSuiteArchive.suite_id)
            .where(TestSuiteArchive.suite_id == TestSuite.id)
            .exists()
        )
    )
    if suite_id is not None:
        suites_query = suites_query.where(TestSuite.id == suite_id)
    suites = db.scalars(suites_query.order_by(TestSuite.name.asc())).all()

    now = datetime.now(timezone.utc)
    ranked = []
    for suite in suites:
        cases = db.scalars(
            select(TestCase).where(TestCase.suite_id == suite.id).order_by(TestCase.name.asc())
        ).all()
        for case in cases:
            rows = db.execute(
                select(TestResult.status, TestRun.started_at, TestResult.error_message)
                .join(TestRun, TestRun.id == TestResult.run_id)
                .where(TestResult.case_id == case.id, TestRun.status != "running")
                .order_by(TestRun.started_at.desc(), TestRun.id.desc())
                .limit(samples)
            ).all()

            observed = len(rows)
            failed = sum(1 for row in rows if row.status == "failed")
            failure_rate = round(failed / observed * 100, 2) if observed else 0.0
            last_executed = rows[0].started_at if rows else None
            if last_executed is not None and last_executed.tzinfo is None:
                last_executed = last_executed.replace(tzinfo=timezone.utc)
            stale_days = max(0, (now - last_executed).days) if last_executed else None
            freshness_points = (
                25 if stale_days is None
                else round(min(stale_days / stale_after_days, 1) * 25, 2)
            )
            priority = case.priority
            failure_points = round(failure_rate * 0.7, 2)
            priority_points = _PRIORITY_WEIGHT.get(priority, 10)
            score = min(100, round(failure_points + priority_points + freshness_points, 2))
            band = "high" if score >= 70 else "medium" if score >= 40 else "low"

            ranked.append({
                "case_id": case.id,
                "suite_id": suite.id,
                "suite_name": suite.name,
                "case_name": case.name,
                "priority": priority,
                "risk_score": score,
                "risk_band": band,
                "sample_runs": observed,
                "failed_runs": failed,
                "failure_rate_percent": failure_rate,
                "last_executed_at": last_executed,
                "days_since_last_execution": stale_days,
                "never_executed": last_executed is None,
                "latest_error": (rows[0].error_message or "")[:300] if rows and rows[0].status == "failed" else "",
            })

    ranked.sort(key=lambda item: (-item["risk_score"], item["suite_name"].lower(), item["case_name"].lower()))
    selected = ranked[:limit]
    return {
        "policy": {"samples_per_case": samples, "stale_after_days": stale_after_days},
        "summary": {
            "total_cases": len(ranked),
            "returned_cases": len(selected),
            "high_risk": sum(item["risk_band"] == "high" for item in ranked),
            "medium_risk": sum(item["risk_band"] == "medium" for item in ranked),
            "low_risk": sum(item["risk_band"] == "low" for item in ranked),
            "never_executed": sum(item["never_executed"] for item in ranked),
        },
        "items": selected,
    }
