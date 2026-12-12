from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.entities import TestResult, TestRun

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/environment-health")
def environment_health(
    runs_per_host: int = Query(default=20, ge=1, le=100),
    latency_budget_ms: int = Query(default=3000, ge=1, le=600000),
    db: Session = Depends(get_db),
):
    """Score target hosts using recent check outcomes and response-time percentiles."""
    runs = db.scalars(
        select(TestRun)
        .where(TestRun.status != "running")
        .order_by(TestRun.started_at.desc(), TestRun.id.desc())
    ).all()
    grouped = {}
    for run in runs:
        host = (urlparse(run.target_url).hostname or "unknown").lower()
        bucket = grouped.setdefault(host, [])
        if len(bucket) < runs_per_host:
            bucket.append(run)

    output = []
    for host, host_runs in grouped.items():
        run_ids = [run.id for run in host_runs]
        result_rows = db.execute(
            select(TestResult.status, TestResult.duration_ms)
            .where(TestResult.run_id.in_(run_ids))
        ).all() if run_ids else []
        passed = sum(1 for row in result_rows if row.status == "passed")
        failed = sum(1 for row in result_rows if row.status == "failed")
        checks = passed + failed
        durations = sorted(max(0, int(row.duration_ms or 0)) for row in result_rows)
        p95 = durations[max(0, (95 * len(durations) + 99) // 100 - 1)] if durations else None
        pass_rate = round(passed / checks * 100, 2) if checks else 0.0
        latency_score = (
            100.0 if p95 is None or p95 <= latency_budget_ms
            else max(0.0, round(latency_budget_ms / p95 * 100, 2))
        )
        score = round(pass_rate * 0.7 + latency_score * 0.3, 2)
        output.append({
            "host": host,
            "runs_observed": len(host_runs),
            "passed_checks": passed,
            "failed_checks": failed,
            "pass_rate_percent": pass_rate,
            "p95_duration_ms": p95,
            "latency_budget_ms": latency_budget_ms,
            "latency_score": latency_score,
            "health_score": score,
            "health_band": "healthy" if score >= 90 else "degraded" if score >= 70 else "critical",
            "latest_run_at": host_runs[0].started_at,
        })

    output.sort(key=lambda item: (-item["health_score"], item["host"]))
    return {
        "policy": {"runs_per_host": runs_per_host, "latency_budget_ms": latency_budget_ms},
        "summary": {
            "environments": len(output),
            "healthy": sum(item["health_band"] == "healthy" for item in output),
            "degraded": sum(item["health_band"] == "degraded" for item in output),
            "critical": sum(item["health_band"] == "critical" for item in output),
        },
        "environments": output,
    }
