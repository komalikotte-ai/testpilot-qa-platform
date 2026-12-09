from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
import csv
from io import StringIO
from sqlalchemy import select, case as sql_case
from sqlalchemy.orm import Session, selectinload
from app.db.session import get_db
from app.models.entities import TestSuite, TestCase, TestRun, TestResult, TestAttempt, TestCasePriority, TestRunNote
from app.schemas.contracts import RunCreate, RunOut, SelectedRunCreate, RunBulkDelete, RunNoteCreate
from app.services.execution import execute_case

router = APIRouter(prefix="/api/v1", tags=["Test Runs"])

priority_order = sql_case(
    (TestCasePriority.priority == "critical", 0),
    (TestCasePriority.priority == "high", 1),
    (TestCasePriority.priority == "normal", 2),
    else_=3,
)


@router.post("/suites/{suite_id}/runs", response_model=RunOut, status_code=status.HTTP_201_CREATED)
def execute_suite(suite_id: int, payload: RunCreate, db: Session = Depends(get_db)):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    cases = db.scalars(select(TestCase).outerjoin(TestCasePriority, TestCasePriority.case_id == TestCase.id).where(TestCase.suite_id == suite_id).order_by(priority_order, TestCase.id)).all()
    run = TestRun(suite_id=suite_id, target_url=payload.target_url, status="running", total=len(cases))
    db.add(run)
    db.flush()

    results = [execute_case(case, payload.target_url) for case in cases]
    run.passed = sum(1 for result in results if result["status"] == "passed")
    run.failed = len(results) - run.passed
    run.status = "completed" if run.failed == 0 else "completed_with_failures"
    for result in results:
        db.add(TestResult(run_id=run.id, **result))
    db.commit()
    saved = db.scalar(
        select(TestRun).where(TestRun.id == run.id).options(selectinload(TestRun.results))
    )
    return saved


@router.post("/suites/{suite_id}/runs/selected", response_model=RunOut, status_code=status.HTTP_201_CREATED)
def execute_selected_cases(suite_id: int, payload: SelectedRunCreate, db: Session = Depends(get_db)):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    cases = db.scalars(select(TestCase).outerjoin(TestCasePriority, TestCasePriority.case_id == TestCase.id).where(
        TestCase.suite_id == suite_id, TestCase.id.in_(payload.case_ids)
    ).order_by(priority_order, TestCase.id)).all()
    found_ids = {case.id for case in cases}
    missing_ids = sorted(set(payload.case_ids) - found_ids)
    if missing_ids:
        raise HTTPException(404, f"Case(s) not found in this suite: {', '.join(map(str, missing_ids))}")
    run = TestRun(suite_id=suite_id, target_url=payload.target_url, status="running", total=len(cases))
    db.add(run); db.flush()
    results = [execute_case(case, payload.target_url) for case in cases]
    run.passed = sum(1 for result in results if result["status"] == "passed")
    run.failed = len(results) - run.passed
    run.status = "completed" if run.failed == 0 else "completed_with_failures"
    for result in results:
        db.add(TestResult(run_id=run.id, **result))
    db.commit()
    return db.scalar(select(TestRun).where(TestRun.id == run.id).options(selectinload(TestRun.results)))


@router.get("/runs/results/search")
def search_run_results(
    status_filter: str | None = Query(default=None, alias="status", pattern="^(passed|failed)$"),
    case_contains: str | None = Query(default=None, min_length=1, max_length=160),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(TestResult, TestRun).join(TestRun, TestResult.run_id == TestRun.id)
    if status_filter:
        query = query.where(TestResult.status == status_filter)
    if case_contains and case_contains.strip():
        query = query.where(TestResult.case_name.ilike("%" + case_contains.strip() + "%"))
    rows = db.execute(query.order_by(TestRun.started_at.desc(), TestResult.id.desc()).limit(limit)).all()
    return [{
        "run_id": run.id, "suite_id": run.suite_id, "target_url": run.target_url,
        "started_at": run.started_at, "case_id": result.case_id, "case_name": result.case_name,
        "status": result.status, "expected_status": result.expected_status,
        "actual_status": result.actual_status, "duration_ms": result.duration_ms,
        "error_message": result.error_message,
    } for result, run in rows]


@router.get("/runs", response_model=list[RunOut])
def list_runs(
    limit: int = Query(default=50, ge=1, le=100, description="Maximum number of runs to return."),
    offset: int = Query(default=0, ge=0, description="Number of runs to skip."),
    suite_id: int | None = Query(default=None, ge=1),
    run_status: str | None = Query(default=None, pattern="^(running|completed|completed_with_failures)$"),
    target_contains: str | None = Query(default=None, min_length=1, max_length=255),
    started_after: datetime | None = Query(default=None),
    started_before: datetime | None = Query(default=None),
    db: Session = Depends(get_db),
):
    query = select(TestRun).options(selectinload(TestRun.results))
    if suite_id is not None:
        query = query.where(TestRun.suite_id == suite_id)
    if run_status is not None:
        query = query.where(TestRun.status == run_status)
    if target_contains:
        query = query.where(TestRun.target_url.ilike(f"%{target_contains.strip()}%"))
    if started_after and started_before and started_after > started_before:
        raise HTTPException(422, "started_after must be earlier than or equal to started_before")
    if started_after:
        query = query.where(TestRun.started_at >= started_after)
    if started_before:
        query = query.where(TestRun.started_at <= started_before)
    query = query.order_by(TestRun.id.desc()).limit(limit).offset(offset)
    return db.scalars(query).all()


@router.post("/runs/{run_id}/rerun-failed", response_model=RunOut, status_code=status.HTTP_201_CREATED)
def rerun_failed_cases(run_id: int, db: Session = Depends(get_db)):
    previous = db.scalar(select(TestRun).where(TestRun.id == run_id).options(selectinload(TestRun.results)))
    if not previous:
        raise HTTPException(404, "Test run not found")
    failed_ids = {result.case_id for result in previous.results if result.status == "failed"}
    if not failed_ids:
        raise HTTPException(409, "The selected run has no failed cases to retry")
    cases = db.scalars(
        select(TestCase).outerjoin(TestCasePriority, TestCasePriority.case_id == TestCase.id).where(TestCase.suite_id == previous.suite_id, TestCase.id.in_(failed_ids)).order_by(priority_order, TestCase.id)
    ).all()
    if not cases:
        raise HTTPException(409, "Failed test cases no longer exist in this suite")
    new_run = TestRun(suite_id=previous.suite_id, target_url=previous.target_url, status="running", total=len(cases))
    db.add(new_run)
    db.flush()
    results = [execute_case(case, previous.target_url) for case in cases]
    new_run.passed = sum(1 for result in results if result["status"] == "passed")
    new_run.failed = len(results) - new_run.passed
    new_run.status = "completed" if new_run.failed == 0 else "completed_with_failures"
    for result in results:
        db.add(TestResult(run_id=new_run.id, **result))
    db.commit()
    return db.scalar(select(TestRun).where(TestRun.id == new_run.id).options(selectinload(TestRun.results)))


@router.get("/runs/compare")
def compare_runs(
    first_run_id: int = Query(ge=1),
    second_run_id: int = Query(ge=1),
    db: Session = Depends(get_db),
):
    if first_run_id == second_run_id:
        raise HTTPException(422, "Choose two different run IDs")
    first = db.scalar(select(TestRun).where(TestRun.id == first_run_id).options(selectinload(TestRun.results)))
    second = db.scalar(select(TestRun).where(TestRun.id == second_run_id).options(selectinload(TestRun.results)))
    if not first or not second:
        raise HTTPException(404, "One or both test runs were not found")
    first_by_case = {result.case_id: result for result in first.results}
    second_by_case = {result.case_id: result for result in second.results}
    case_ids = sorted(set(first_by_case) | set(second_by_case))
    comparisons = []
    for case_id in case_ids:
        left = first_by_case.get(case_id)
        right = second_by_case.get(case_id)
        comparisons.append({
            "case_id": case_id,
            "case_name": (right or left).case_name,
            "first_status": left.status if left else "not_run",
            "second_status": right.status if right else "not_run",
            "first_duration_ms": left.duration_ms if left else None,
            "second_duration_ms": right.duration_ms if right else None,
            "status_changed": bool(left and right and left.status != right.status),
        })
    return {"first_run_id": first.id, "second_run_id": second.id, "cases": comparisons}


@router.get("/runs/{run_id}/export/json")
def export_run_json(run_id: int, db: Session = Depends(get_db)):
    run = db.scalar(select(TestRun).where(TestRun.id == run_id).options(selectinload(TestRun.results)))
    if not run:
        raise HTTPException(404, "Test run not found")
    return {
        "format": "testpilot-run-v1",
        "run": {
            "id": run.id, "suite_id": run.suite_id, "target_url": run.target_url,
            "status": run.status, "total": run.total, "passed": run.passed,
            "failed": run.failed, "started_at": run.started_at,
        },
        "results": [{
            "case_id": item.case_id, "case_name": item.case_name, "status": item.status,
            "expected_status": item.expected_status, "actual_status": item.actual_status,
            "duration_ms": item.duration_ms, "error_message": item.error_message,
        } for item in run.results],
    }


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(run_id: int, db: Session = Depends(get_db)):
    run = db.scalar(select(TestRun).where(TestRun.id == run_id).options(selectinload(TestRun.results)))
    if not run:
        raise HTTPException(404, "Test run not found")
    return run



@router.post("/runs/{run_id}/rerun", response_model=RunOut, status_code=status.HTTP_201_CREATED)
def rerun_execution(run_id: int, db: Session = Depends(get_db)):
    previous = db.get(TestRun, run_id)
    if not previous:
        raise HTTPException(404, "Test run not found")
    suite = db.get(TestSuite, previous.suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    cases = db.scalars(
        select(TestCase).outerjoin(TestCasePriority, TestCasePriority.case_id == TestCase.id).where(TestCase.suite_id == suite.id).order_by(priority_order, TestCase.id)
    ).all()
    new_run = TestRun(
        suite_id=suite.id,
        target_url=previous.target_url,
        status="running",
        total=len(cases),
    )
    db.add(new_run)
    db.flush()
    results = [execute_case(case, previous.target_url) for case in cases]
    new_run.passed = sum(1 for result in results if result["status"] == "passed")
    new_run.failed = len(results) - new_run.passed
    new_run.status = "completed" if new_run.failed == 0 else "completed_with_failures"
    for result in results:
        db.add(TestResult(run_id=new_run.id, **result))
    db.commit()
    return db.scalar(
        select(TestRun).where(TestRun.id == new_run.id).options(selectinload(TestRun.results))
    )



@router.get("/runs/export/csv")
def export_run_history_csv(db: Session = Depends(get_db)):
    records = db.scalars(
        select(TestRun).options(selectinload(TestRun.results)).order_by(TestRun.id.desc())
    ).all()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "run_id", "suite_id", "target_url", "status", "total",
        "passed", "failed", "started_at", "case_id", "case_name",
        "case_status", "expected_status", "actual_status", "duration_ms", "error_message",
    ])
    for run in records:
        if not run.results:
            writer.writerow([
                run.id, run.suite_id, run.target_url, run.status, run.total,
                run.passed, run.failed, run.started_at.isoformat(), "", "", "", "", "", "", "",
            ])
            continue
        for result in run.results:
            writer.writerow([
                run.id, run.suite_id, run.target_url, run.status, run.total,
                run.passed, run.failed, run.started_at.isoformat(), result.case_id,
                result.case_name, result.status, result.expected_status,
                result.actual_status if result.actual_status is not None else "",
                result.duration_ms, result.error_message,
            ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="testpilot-run-history.csv"'},
    )


@router.post("/runs/bulk-delete")
def bulk_delete_runs(payload: RunBulkDelete, db: Session = Depends(get_db)):
    records = db.scalars(select(TestRun).where(TestRun.id.in_(payload.ids))).all()
    found_ids = {run.id for run in records}
    missing_ids = sorted(set(payload.ids) - found_ids)
    if missing_ids:
        raise HTTPException(404, f"Run(s) not found: {', '.join(map(str, missing_ids))}")
    for run in records:
        db.delete(run)
    db.commit()
    return {"deleted_count": len(records)}


@router.delete("/runs/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_run(run_id: int, db: Session = Depends(get_db)):
    run = db.get(TestRun, run_id)
    if not run:
        raise HTTPException(404, "Test run not found")
    db.delete(run)
    db.commit()


@router.get("/runs/results/export/csv")
def export_filtered_results_csv(
    status_filter: str | None = Query(default=None, alias="status", pattern="^(passed|failed)$"),
    case_contains: str | None = Query(default=None, min_length=1, max_length=160),
    suite_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
):
    query = select(TestResult, TestRun).join(TestRun, TestResult.run_id == TestRun.id)
    if status_filter:
        query = query.where(TestResult.status == status_filter)
    if case_contains and case_contains.strip():
        query = query.where(TestResult.case_name.ilike("%" + case_contains.strip() + "%"))
    if suite_id is not None:
        query = query.where(TestRun.suite_id == suite_id)
    rows = db.execute(query.order_by(TestRun.started_at.desc(), TestResult.id.desc())).all()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["run_id", "suite_id", "started_at", "target_url", "case_id", "case_name", "status", "expected_status", "actual_status", "duration_ms", "error_message"])
    for result, run in rows:
        writer.writerow([run.id, run.suite_id, run.started_at.isoformat(), run.target_url, result.case_id, result.case_name, result.status, result.expected_status, result.actual_status if result.actual_status is not None else "", result.duration_ms, result.error_message])
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="testpilot-filtered-results.csv"'})


@router.get("/runs/{run_id}/export/junit")
def export_run_junit_xml(run_id: int, db: Session = Depends(get_db)):
    """Export a saved run using the widely supported JUnit XML report format."""
    from xml.etree.ElementTree import Element, SubElement, tostring
    from fastapi.responses import Response

    run = db.scalar(
        select(TestRun).where(TestRun.id == run_id).options(selectinload(TestRun.results))
    )
    if not run:
        raise HTTPException(404, "Test run not found")

    suite = db.get(TestSuite, run.suite_id)
    suite_name = suite.name if suite else f"Suite {run.suite_id}"
    failures = sum(1 for result in run.results if result.status == "failed")
    skipped = sum(1 for result in run.results if result.status not in {"passed", "failed"})
    duration_seconds = sum(max(result.duration_ms, 0) for result in run.results) / 1000

    root = Element("testsuites")
    xml_suite = SubElement(
        root,
        "testsuite",
        {
            "name": suite_name,
            "tests": str(len(run.results)),
            "failures": str(failures),
            "errors": "0",
            "skipped": str(skipped),
            "time": f"{duration_seconds:.3f}",
            "timestamp": run.started_at.isoformat(),
        },
    )
    for result in run.results:
        case = SubElement(
            xml_suite,
            "testcase",
            {
                "name": result.case_name,
                "classname": suite_name,
                "time": f"{max(result.duration_ms, 0) / 1000:.3f}",
            },
        )
        if result.status == "failed":
            failure = SubElement(
                case,
                "failure",
                {
                    "message": result.error_message or (
                        f"Expected HTTP {result.expected_status}, got {result.actual_status}"
                    ),
                    "type": "AssertionError",
                },
            )
            failure.text = result.error_message or "HTTP status assertion failed"
        elif result.status not in {"passed", "failed"}:
            skipped_node = SubElement(case, "skipped", {"message": result.error_message or "Test was not completed"})
            skipped_node.text = result.error_message or "Test was not completed"

    xml_content = tostring(root, encoding="unicode", xml_declaration=False)
    return Response(
        content='<?xml version="1.0" encoding="UTF-8"?>' + xml_content,
        media_type="application/xml",
        headers={"Content-Disposition": f'attachment; filename="testpilot-run-{run_id}.xml"'},
    )


@router.post("/runs/{run_id}/retry-failed-with-attempts")
def retry_failed_with_attempt_history(
    run_id: int,
    max_attempts: int = Query(default=3, ge=1, le=5, description="Maximum total attempts per failed case, including the first retry."),
    db: Session = Depends(get_db),
):
    """Retry failed cases until they pass or the configured attempt limit is reached."""
    previous = db.scalar(select(TestRun).where(TestRun.id == run_id).options(selectinload(TestRun.results)))
    if not previous:
        raise HTTPException(404, "Test run not found")
    failed_ids = {result.case_id for result in previous.results if result.status == "failed"}
    if not failed_ids:
        raise HTTPException(409, "The selected run has no failed cases to retry")
    cases = db.scalars(
        select(TestCase).where(TestCase.suite_id == previous.suite_id, TestCase.id.in_(failed_ids)).order_by(TestCase.id)
    ).all()
    if not cases:
        raise HTTPException(409, "Failed test cases no longer exist in this suite")

    retry_run = TestRun(
        suite_id=previous.suite_id,
        target_url=previous.target_url,
        status="running",
        total=len(cases),
    )
    db.add(retry_run)
    db.flush()
    attempt_output = []
    final_results = []
    for case in cases:
        latest = None
        for attempt_number in range(1, max_attempts + 1):
            latest = execute_case(case, previous.target_url)
            db.add(TestAttempt(
                run_id=retry_run.id,
                case_id=case.id,
                attempt_number=attempt_number,
                status=latest["status"],
                actual_status=latest["actual_status"],
                duration_ms=latest["duration_ms"],
                error_message=latest["error_message"],
            ))
            attempt_output.append({
                "case_id": case.id,
                "case_name": case.name,
                "attempt_number": attempt_number,
                "status": latest["status"],
                "actual_status": latest["actual_status"],
                "duration_ms": latest["duration_ms"],
                "error_message": latest["error_message"],
            })
            if latest["status"] == "passed":
                break
        final_results.append(latest)
        db.add(TestResult(run_id=retry_run.id, **latest))
    retry_run.passed = sum(1 for result in final_results if result["status"] == "passed")
    retry_run.failed = len(final_results) - retry_run.passed
    retry_run.status = "completed" if retry_run.failed == 0 else "completed_with_failures"
    db.commit()
    saved = db.scalar(
        select(TestRun).where(TestRun.id == retry_run.id).options(selectinload(TestRun.results))
    )
    return {
        "run": RunOut.model_validate(saved, from_attributes=True).model_dump(mode="json"),
        "max_attempts": max_attempts,
        "attempts": attempt_output,
    }


@router.get("/runs/{run_id}/attempts")
def list_run_attempts(run_id: int, db: Session = Depends(get_db)):
    """Return retry attempt history for a run, ordered by case and attempt number."""
    if not db.get(TestRun, run_id):
        raise HTTPException(404, "Test run not found")
    records = db.scalars(
        select(TestAttempt).where(TestAttempt.run_id == run_id)
        .order_by(TestAttempt.case_id, TestAttempt.attempt_number)
    ).all()
    return [{
        "id": item.id,
        "run_id": item.run_id,
        "case_id": item.case_id,
        "attempt_number": item.attempt_number,
        "status": item.status,
        "actual_status": item.actual_status,
        "duration_ms": item.duration_ms,
        "error_message": item.error_message,
        "created_at": item.created_at,
    } for item in records]


@router.post("/runs/{run_id}/notes", status_code=status.HTTP_201_CREATED)
def create_run_note(run_id: int, payload: RunNoteCreate, db: Session = Depends(get_db)):
    if not db.get(TestRun, run_id):
        raise HTTPException(404, "Test run not found")
    note = TestRunNote(run_id=run_id, body=payload.body.strip(), author=payload.author.strip())
    db.add(note)
    db.commit()
    db.refresh(note)
    return {
        "id": note.id, "run_id": note.run_id, "body": note.body,
        "author": note.author, "created_at": note.created_at, "updated_at": note.updated_at,
    }


@router.get("/runs/{run_id}/notes")
def list_run_notes(run_id: int, db: Session = Depends(get_db)):
    if not db.get(TestRun, run_id):
        raise HTTPException(404, "Test run not found")
    notes = db.scalars(
        select(TestRunNote).where(TestRunNote.run_id == run_id)
        .order_by(TestRunNote.created_at, TestRunNote.id)
    ).all()
    return [{
        "id": note.id, "run_id": note.run_id, "body": note.body,
        "author": note.author, "created_at": note.created_at, "updated_at": note.updated_at,
    } for note in notes]


@router.delete("/runs/{run_id}/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_run_note(run_id: int, note_id: int, db: Session = Depends(get_db)):
    note = db.get(TestRunNote, note_id)
    if not note or note.run_id != run_id:
        raise HTTPException(404, "Run note not found")
    db.delete(note)
    db.commit()
