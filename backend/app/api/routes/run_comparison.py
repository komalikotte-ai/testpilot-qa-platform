from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from app.db.session import get_db
from app.models.entities import TestRun

router = APIRouter(prefix="/api/v1/runs", tags=["Run Comparison"])


@router.get("/compare-detailed")
def compare_runs_detailed(
    first_run_id: int = Query(ge=1),
    second_run_id: int = Query(ge=1),
    db: Session = Depends(get_db),
):
    """Classify case-level changes between two saved executions."""
    if first_run_id == second_run_id:
        raise HTTPException(422, "Choose two different run IDs")
    first = db.scalar(select(TestRun).where(TestRun.id == first_run_id).options(selectinload(TestRun.results)))
    second = db.scalar(select(TestRun).where(TestRun.id == second_run_id).options(selectinload(TestRun.results)))
    if not first or not second:
        raise HTTPException(404, "One or both test runs were not found")
    left = {result.case_id: result for result in first.results}
    right = {result.case_id: result for result in second.results}
    items = []
    counts = {"regressed": 0, "recovered": 0, "unchanged": 0, "newly_included": 0, "removed": 0}
    for case_id in sorted(set(left) | set(right)):
        old, new = left.get(case_id), right.get(case_id)
        if old is None:
            category = "newly_included"
        elif new is None:
            category = "removed"
        elif old.status == "passed" and new.status == "failed":
            category = "regressed"
        elif old.status == "failed" and new.status == "passed":
            category = "recovered"
        else:
            category = "unchanged"
        counts[category] += 1
        items.append({
            "case_id": case_id,
            "case_name": (new or old).case_name,
            "category": category,
            "previous_status": old.status if old else None,
            "current_status": new.status if new else None,
            "duration_delta_ms": (new.duration_ms - old.duration_ms) if old and new else None,
        })
    return {"first_run_id": first.id, "second_run_id": second.id, "summary": counts, "cases": items}
