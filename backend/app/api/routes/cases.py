from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
import csv
from io import StringIO
from fastapi.responses import StreamingResponse
import csv
from io import StringIO
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.entities import TestCase, TestSuite, CaseTag
from app.schemas.contracts import CaseCreate, CaseUpdate, CaseOut, CaseBulkCreate, CaseBulkDelete, CaseTagsUpdate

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
    if tag is not None:
        normalized_tag = tag.strip().lower()
        query = query.where(
            TestCase.id.in_(select(CaseTag.case_id).where(CaseTag.tag == normalized_tag))
        )
    query = query.limit(limit).offset(offset)
    return db.scalars(query).all()


@router.post("", response_model=CaseOut, status_code=status.HTTP_201_CREATED)
def create_case(payload: CaseCreate, db: Session = Depends(get_db)):
    if not db.get(TestSuite, payload.suite_id):
        raise HTTPException(404, "Test suite not found")
    case = TestCase(**payload.model_dump())
    db.add(case)
    db.commit()
    db.refresh(case)
    return case


@router.patch("/{case_id}", response_model=CaseOut)
def update_case(case_id: int, payload: CaseUpdate, db: Session = Depends(get_db)):
    case = db.get(TestCase, case_id)
    if not case:
        raise HTTPException(404, "Test case not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(case, key, value)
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

    created = [TestCase(**item.model_dump()) for item in payload.cases]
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


@router.get("/{case_id}/tags")
def list_case_tags(case_id: int, db: Session = Depends(get_db)):
    """List the normalized labels attached to one test case."""
    if not db.get(TestCase, case_id):
        raise HTTPException(404, "Test case not found")
    tags = db.scalars(
        select(CaseTag.tag).where(CaseTag.case_id == case_id).order_by(CaseTag.tag)
    ).all()
    return {"case_id": case_id, "tags": tags}


@router.put("/{case_id}/tags")
def replace_case_tags(
    case_id: int,
    payload: CaseTagsUpdate,
    db: Session = Depends(get_db),
):
    """Atomically replace all tags for a case; an empty list clears its labels."""
    if not db.get(TestCase, case_id):
        raise HTTPException(404, "Test case not found")

    existing = db.scalars(select(CaseTag).where(CaseTag.case_id == case_id)).all()
    for item in existing:
        db.delete(item)
    db.flush()

    db.add_all(CaseTag(case_id=case_id, tag=tag) for tag in payload.tags)
    db.commit()
    return {"case_id": case_id, "tags": sorted(payload.tags), "count": len(payload.tags)}
