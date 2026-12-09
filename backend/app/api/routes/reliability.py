from math import sqrt
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.entities import TestResult, TestRun

router = APIRouter(prefix="/api/v1/reliability", tags=["Reliability"])


def wilson_interval(successes: int, trials: int, z_score: float = 1.959963984540054) -> tuple[float, float]:
    """Return a two-sided Wilson score interval as percentages."""
    if trials <= 0:
        return 0.0, 0.0
    proportion = successes / trials
    denominator = 1 + z_score * z_score / trials
    center = (proportion + z_score * z_score / (2 * trials)) / denominator
    margin = z_score * sqrt((proportion * (1 - proportion) / trials) + (z_score * z_score / (4 * trials * trials))) / denominator
    return round(max(0.0, center - margin) * 100, 2), round(min(1.0, center + margin) * 100, 2)


@router.get("/flaky-confidence")
def flaky_confidence(
    minimum_runs: int = Query(default=5, ge=2, le=500),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Rank cases with mixed outcomes and quantify uncertainty in their observed failure rate."""
    rows = db.execute(
        select(TestResult.case_id, TestResult.case_name, TestResult.status)
        .join(TestRun, TestResult.run_id == TestRun.id)
        .where(TestResult.status.in_(["passed", "failed"]))
        .order_by(TestRun.started_at.desc(), TestResult.id.desc())
    ).all()
    grouped = {}
    for case_id, case_name, status in rows:
        item = grouped.setdefault(case_id, {"case_id": case_id, "case_name": case_name, "passed": 0, "failed": 0})
        item[status] += 1

    output = []
    for item in grouped.values():
        trials = item["passed"] + item["failed"]
        if trials < minimum_runs or not item["passed"] or not item["failed"]:
            continue
        lower, upper = wilson_interval(item["failed"], trials)
        output.append({
            **item,
            "runs_observed": trials,
            "flaky_rate": round(item["failed"] / trials * 100, 2),
            "confidence_level": 95,
            "lower_bound": lower,
            "upper_bound": upper,
        })
    output.sort(key=lambda item: (item["upper_bound"] - item["lower_bound"], item["runs_observed"]), reverse=False)
    return output[:limit]
