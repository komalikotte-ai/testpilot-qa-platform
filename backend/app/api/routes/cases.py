from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
import csv
from io import StringIO
from fastapi.responses import StreamingResponse
import csv
from io import StringIO
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.entities import TestCase, TestSuite, TestCaseOwner
from app.schemas.contracts import CaseCreate, CaseUpdate, CaseOut, CaseBulkCreate, CaseBulkDelete, CaseOwnerUpdate

router = APIRouter(prefix="/api/v1/cases", tags=["Test Cases"])


@router.get("", response_model=list[CaseOut])
def list_cases(
    suite_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=100, description="Maximum number of cases to return."),
    offset: int = Query(default=0, ge=0, description="Number of cases to skip."),
    search: str | None = Query(default=None, min_length=1, max_length=160),
    expected_status: int | None = Query(default=None, ge=100, le=599),
    tag: str | None = Query(default=None, min_length=1, max_length=40),
    db: Session = Depends(get_db),
):
    query = select(TestCase).order_by(TestCase.id.desc())
    if suite_id is not None:
        query = query.where(TestCase.suite_id == suite_id)
    if search:
        term = search.strip().lower()
        if term:
            query = query.where(
                func.lower(TestCase.name).contains(term)
                | func.lower(TestCase.description).contains(term)
                | func.lower(TestCase.target_path).contains(term)
            )
    if expected_status is not None:
        query = query.where(TestCase.expected_status == expected_status)
    if tag:
        from app.models.entities import TestCaseTag
        query = query.join(TestCaseTag, TestCaseTag.case_id == TestCase.id).where(TestCaseTag.name == tag.strip().lower())
    query = query.limit(limit).offset(offset)
    return db.scalars(query).all()


@router.post("", response_model=CaseOut, status_code=status.HTTP_201_CREATED)
def create_case(payload: CaseCreate, db: Session = Depends(get_db)):
    if not db.get(TestSuite, payload.suite_id):
        raise HTTPException(404, "Test suite not found")
    data = payload.model_dump(exclude={"priority", "tags"})
    case = TestCase(**data)
    case.priority = payload.priority
    case.tags = payload.tags
    db.add(case)
    db.commit()
    db.refresh(case)
    return case


@router.patch("/{case_id}", response_model=CaseOut)
def update_case(case_id: int, payload: CaseUpdate, db: Session = Depends(get_db)):
    case = db.get(TestCase, case_id)
    if not case:
        raise HTTPException(404, "Test case not found")
    updates = payload.model_dump(exclude_unset=True)
    priority = updates.pop("priority", None)
    tags = updates.pop("tags", None)
    for key, value in updates.items():
        setattr(case, key, value)
    if priority is not None:
        case.priority = priority
    if tags is not None:
        case.tags = tags
    db.commit()
    db.refresh(case)
    return case


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(case_id: int, db: Session = Depends(get_db)):
    case = db.get(TestCase, case_id)
    if not case:
        raise HTTPException(404, "Test case not found")
    db.delete(case)
    db.commit()



@router.post("/bulk", response_model=list[CaseOut], status_code=status.HTTP_201_CREATED)
def bulk_create_cases(payload: CaseBulkCreate, db: Session = Depends(get_db)):
    suite_ids = {item.suite_id for item in payload.cases}
    existing_ids = set(db.scalars(select(TestSuite.id).where(TestSuite.id.in_(suite_ids))).all())
    missing_ids = sorted(suite_ids - existing_ids)
    if missing_ids:
        raise HTTPException(404, f"Test suite(s) not found: {', '.join(map(str, missing_ids))}")

    created = []
    for item in payload.cases:
        case = TestCase(**item.model_dump(exclude={"priority", "tags"}))
        case.priority = item.priority
        case.tags = item.tags
        created.append(case)
    db.add_all(created)
    db.commit()
    for case in created:
        db.refresh(case)
    return created



@router.post("/bulk-delete")
def bulk_delete_cases(payload: CaseBulkDelete, db: Session = Depends(get_db)):
    records = db.scalars(select(TestCase).where(TestCase.id.in_(payload.ids))).all()
    found_ids = {case.id for case in records}
    missing_ids = sorted(set(payload.ids) - found_ids)
    if missing_ids:
        raise HTTPException(404, f"Test case(s) not found: {', '.join(map(str, missing_ids))}")
    for case in records:
        db.delete(case)
    db.commit()
    return {"deleted_count": len(records)}


@router.post("/{case_id}/duplicate", response_model=CaseOut, status_code=status.HTTP_201_CREATED)
def duplicate_case(case_id: int, db: Session = Depends(get_db)):
    original = db.get(TestCase, case_id)
    if not original:
        raise HTTPException(404, "Test case not found")
    duplicate = TestCase(
        suite_id=original.suite_id,
        name=f"{original.name} (copy)",
        description=original.description,
        target_path=original.target_path,
        expected_status=original.expected_status,
        priority=original.priority,
        tags=original.tags,
    )
    db.add(duplicate)
    db.commit()
    db.refresh(duplicate)
    return duplicate


@router.get("/{case_id}/history")
def case_execution_history(case_id: int, db: Session = Depends(get_db)):
    case = db.get(TestCase, case_id)
    if not case:
        raise HTTPException(404, "Test case not found")
    from app.models.entities import TestResult, TestRun
    rows = db.execute(
        select(TestResult, TestRun).join(TestRun, TestResult.run_id == TestRun.id)
        .where(TestResult.case_id == case_id).order_by(TestRun.started_at.desc()).limit(50)
    ).all()
    return [{
        "run_id": run.id, "started_at": run.started_at, "target_url": run.target_url,
        "run_status": run.status, "status": result.status,
        "expected_status": result.expected_status, "actual_status": result.actual_status,
        "duration_ms": result.duration_ms, "error_message": result.error_message,
    } for result, run in rows]


@router.get("/export/csv")
def export_cases_csv(
    suite_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
):
    query = select(TestCase).order_by(TestCase.suite_id, TestCase.id)
    if suite_id is not None:
        query = query.where(TestCase.suite_id == suite_id)
    records = db.scalars(query).all()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["case_id", "suite_id", "name", "description", "target_path", "expected_status", "created_at"])
    for case in records:
        writer.writerow([
            case.id, case.suite_id, case.name, case.description,
            case.target_path, case.expected_status, case.created_at.isoformat(),
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="testpilot-test-cases.csv"'},
    )


@router.post("/import-csv", response_model=list[CaseOut], status_code=status.HTTP_201_CREATED)
def import_cases_csv(
    content: str = Body(..., media_type="text/csv", min_length=1, max_length=200000),
    suite_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
):
    reader = csv.DictReader(StringIO(content))
    required = {"name", "target_path", "expected_status"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise HTTPException(422, "CSV must include name, target_path, and expected_status columns")
    rows = list(reader)
    if not rows or len(rows) > 100:
        raise HTTPException(422, "CSV must contain between 1 and 100 test cases")
    validated = []
    for row_number, row in enumerate(rows, start=2):
        try:
            row_suite_id = int(row.get("suite_id") or suite_id or 0)
            case = CaseCreate(
                suite_id=row_suite_id,
                name=(row.get("name") or "").strip(),
                description=(row.get("description") or "").strip(),
                target_path=(row.get("target_path") or "").strip(),
                expected_status=int(row.get("expected_status") or 200),
            )
        except Exception as exc:
            raise HTTPException(422, f"Invalid CSV row {row_number}: {str(exc)}") from exc
        validated.append(case)
    suite_ids = {item.suite_id for item in validated}
    existing_ids = set(db.scalars(select(TestSuite.id).where(TestSuite.id.in_(suite_ids))).all())
    missing_ids = sorted(suite_ids - existing_ids)
    if missing_ids:
        raise HTTPException(404, f"Test suite(s) not found: {', '.join(map(str, missing_ids))}")
    created = [TestCase(**item.model_dump()) for item in validated]
    db.add_all(created)
    db.commit()
    for case in created:
        db.refresh(case)
    return created


@router.get("/{case_id}/history/export/csv")
def export_case_history_csv(case_id: int, status_filter: str | None = Query(default=None, alias="status", pattern="^(passed|failed)$"), db: Session = Depends(get_db)):
    case = db.get(TestCase, case_id)
    if not case:
        raise HTTPException(404, "Test case not found")
    from app.models.entities import TestResult, TestRun
    query = select(TestResult, TestRun).join(TestRun, TestResult.run_id == TestRun.id).where(TestResult.case_id == case_id)
    if status_filter:
        query = query.where(TestResult.status == status_filter)
    rows = db.execute(query.order_by(TestRun.started_at.desc())).all()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["case_id", "case_name", "run_id", "started_at", "target_url", "run_status", "case_status", "expected_status", "actual_status", "duration_ms", "error_message"])
    for result, run in rows:
        writer.writerow([case.id, case.name, run.id, run.started_at.isoformat(), run.target_url, run.status, result.status, result.expected_status, result.actual_status if result.actual_status is not None else "", result.duration_ms, result.error_message])
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="testpilot-case-{case_id}-history.csv"'})


@router.get("/{case_id}/history/page")
def paginated_case_execution_history(
    case_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status_filter: str | None = Query(default=None, alias="status", pattern="^(passed|failed)$"),
    db: Session = Depends(get_db),
):
    """Return a bounded, filterable page of execution history for one case."""
    from app.models.entities import TestResult, TestRun

    if not db.get(TestCase, case_id):
        raise HTTPException(404, "Test case not found")

    base_query = (
        select(TestResult, TestRun)
        .join(TestRun, TestResult.run_id == TestRun.id)
        .where(TestResult.case_id == case_id)
    )
    if status_filter:
        base_query = base_query.where(TestResult.status == status_filter)

    total = db.scalar(
        select(func.count()).select_from(base_query.subquery())
    ) or 0
    rows = db.execute(
        base_query.order_by(TestRun.started_at.desc(), TestRun.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    items = [{
        "run_id": run.id,
        "started_at": run.started_at,
        "target_url": run.target_url,
        "run_status": run.status,
        "status": result.status,
        "expected_status": result.expected_status,
        "actual_status": result.actual_status,
        "duration_ms": result.duration_ms,
        "error_message": result.error_message,
    } for result, run in rows]
    return {
        "case_id": case_id,
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items,
    }


@router.put("/{case_id}/owner")
def assign_case_owner(case_id: int, payload: CaseOwnerUpdate, db: Session = Depends(get_db)):
    if not db.get(TestCase, case_id):
        raise HTTPException(404, "Test case not found")
    assignment = db.get(TestCaseOwner, case_id)
    if assignment is None:
        assignment = TestCaseOwner(case_id=case_id, owner=payload.owner)
        db.add(assignment)
    else:
        assignment.owner = payload.owner
    db.commit()
    db.refresh(assignment)
    return {"case_id": assignment.case_id, "owner": assignment.owner, "assigned_at": assignment.assigned_at}


@router.get("/{case_id}/owner")
def get_case_owner(case_id: int, db: Session = Depends(get_db)):
    if not db.get(TestCase, case_id):
        raise HTTPException(404, "Test case not found")
    assignment = db.get(TestCaseOwner, case_id)
    if assignment is None:
        return {"case_id": case_id, "owner": None, "assigned_at": None}
    return {"case_id": assignment.case_id, "owner": assignment.owner, "assigned_at": assignment.assigned_at}


@router.delete("/{case_id}/owner", status_code=status.HTTP_204_NO_CONTENT)
def remove_case_owner(case_id: int, db: Session = Depends(get_db)):
    if not db.get(TestCase, case_id):
        raise HTTPException(404, "Test case not found")
    assignment = db.get(TestCaseOwner, case_id)
    if assignment is not None:
        db.delete(assignment)
        db.commit()
