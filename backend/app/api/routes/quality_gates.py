"""Suite-level release quality gate configuration and evaluation."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.entities import QualityGatePolicy, TestRun, TestSuite
from app.schemas.contracts import QualityGatePolicyUpsert


router = APIRouter(prefix="/api/v1", tags=["Quality gates"])


def _policy_payload(policy: QualityGatePolicy) -> dict:
    return {
        "suite_id": policy.suite_id,
        "minimum_pass_rate": policy.minimum_pass_rate,
        "maximum_failed_cases": policy.maximum_failed_cases,
        "maximum_duration_ms": policy.maximum_duration_ms,
        "enabled": policy.enabled,
        "created_at": policy.created_at,
        "updated_at": policy.updated_at,
    }


@router.get("/suites/{suite_id}/quality-gate")
def get_quality_gate(suite_id: int, db: Session = Depends(get_db)):
    """Read the release criteria configured for a suite."""
    if not db.get(TestSuite, suite_id):
        raise HTTPException(404, "Test suite not found")
    policy = db.scalar(
        select(QualityGatePolicy).where(QualityGatePolicy.suite_id == suite_id)
    )
    if not policy:
        raise HTTPException(404, "Quality gate is not configured for this suite")
    return _policy_payload(policy)


@router.put(
    "/suites/{suite_id}/quality-gate",
    status_code=status.HTTP_200_OK,
)
def upsert_quality_gate(
    suite_id: int,
    payload: QualityGatePolicyUpsert,
    db: Session = Depends(get_db),
):
    """Create or replace a suite's quality gate in one transaction."""
    if not db.get(TestSuite, suite_id):
        raise HTTPException(404, "Test suite not found")
    policy = db.scalar(
        select(QualityGatePolicy).where(QualityGatePolicy.suite_id == suite_id)
    )
    if policy is None:
        policy = QualityGatePolicy(suite_id=suite_id, **payload.model_dump())
        db.add(policy)
    else:
        for key, value in payload.model_dump().items():
            setattr(policy, key, value)
    db.commit()
    db.refresh(policy)
    return _policy_payload(policy)


@router.get("/runs/{run_id}/quality-gate")
def evaluate_run_quality_gate(run_id: int, db: Session = Depends(get_db)):
    """Evaluate a completed run against its suite's configured release policy."""
    run = db.scalar(
        select(TestRun)
        .where(TestRun.id == run_id)
        .options(selectinload(TestRun.results))
    )
    if not run:
        raise HTTPException(404, "Test run not found")
    if run.status == "running":
        raise HTTPException(409, "A running test execution cannot be evaluated")

    policy = db.scalar(
        select(QualityGatePolicy).where(QualityGatePolicy.suite_id == run.suite_id)
    )
    if not policy:
        raise HTTPException(404, "Quality gate is not configured for this suite")

    total = len(run.results)
    passed = sum(1 for item in run.results if item.status == "passed")
    failed = sum(1 for item in run.results if item.status == "failed")
    duration_ms = sum(max(item.duration_ms, 0) for item in run.results)
    pass_rate = round((passed / total) * 100, 2) if total else 0.0

    checks = [
        {
            "key": "minimum_pass_rate",
            "passed": pass_rate >= policy.minimum_pass_rate,
            "actual": pass_rate,
            "required": policy.minimum_pass_rate,
        },
        {
            "key": "maximum_failed_cases",
            "passed": failed <= policy.maximum_failed_cases,
            "actual": failed,
            "required": policy.maximum_failed_cases,
        },
    ]
    if policy.maximum_duration_ms is not None:
        checks.append({
            "key": "maximum_duration_ms",
            "passed": duration_ms <= policy.maximum_duration_ms,
            "actual": duration_ms,
            "required": policy.maximum_duration_ms,
        })

    allowed = all(item["passed"] for item in checks) if policy.enabled else True
    return {
        "run_id": run.id,
        "suite_id": run.suite_id,
        "enabled": policy.enabled,
        "decision": "pass" if allowed else "fail",
        "enforced": policy.enabled,
        "metrics": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "pass_rate": pass_rate,
            "duration_ms": duration_ms,
        },
        "checks": checks,
    }
