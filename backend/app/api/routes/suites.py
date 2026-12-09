from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.db.session import get_db
from app.models.entities import TestSuite, TestCase, TestSuiteLabel, TestSuiteArchive
from app.schemas.contracts import SuiteCreate, SuiteUpdate, SuiteOut, CaseCreate

router = APIRouter(prefix="/api/v1/suites", tags=["Test Suites"])


def serialize_suite(db: Session, suite: TestSuite):
    return SuiteOut(
        id=suite.id, name=suite.name, description=suite.description,
        created_at=suite.created_at,
        case_count=len(suite.cases), labels=suite.labels,
        archived=suite.archive_record is not None,
        archived_at=suite.archive_record.archived_at if suite.archive_record else None,
    )


@router.get("", response_model=list[SuiteOut])
def list_suites(
    limit: int = Query(default=50, ge=1, le=100, description="Maximum number of suites to return."),
    offset: int = Query(default=0, ge=0, description="Number of suites to skip."),
    search: str | None = Query(default=None, min_length=1, max_length=120),
    label: str | None = Query(default=None, min_length=1, max_length=40),
    archived: bool | None = Query(default=False),
    db: Session = Depends(get_db),
):
    query = select(TestSuite)
    if search and search.strip():
        from sqlalchemy import func
        term = search.strip().lower()
        query = query.where(func.lower(TestSuite.name).contains(term) | func.lower(TestSuite.description).contains(term))
    if label and label.strip():
        query = query.join(TestSuiteLabel).where(TestSuiteLabel.name == label.strip().lower())
    if archived is True:
        query = query.join(TestSuiteArchive)
    elif archived is False:
        query = query.outerjoin(TestSuiteArchive).where(TestSuiteArchive.suite_id.is_(None))
    query = query.order_by(TestSuite.id.desc()).limit(limit).offset(offset)
    return [serialize_suite(db, suite) for suite in db.scalars(query).all()]


@router.post("", response_model=SuiteOut, status_code=status.HTTP_201_CREATED)
def create_suite(payload: SuiteCreate, db: Session = Depends(get_db)):
    suite = TestSuite(**payload.model_dump())
    db.add(suite)
    db.commit()
    db.refresh(suite)
    return serialize_suite(db, suite)


@router.get("/{suite_id}", response_model=SuiteOut)
def get_suite(suite_id: int, db: Session = Depends(get_db)):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    return serialize_suite(db, suite)


@router.patch("/{suite_id}", response_model=SuiteOut)
def update_suite(suite_id: int, payload: SuiteUpdate, db: Session = Depends(get_db)):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    updates = payload.model_dump(exclude_unset=True)
    if "labels" in updates:
        suite.label_records.clear()
        db.flush()
        suite.labels = updates.pop("labels")
    for key, value in updates.items():
        setattr(suite, key, value)
    db.commit()
    db.refresh(suite)
    return serialize_suite(db, suite)


@router.post("/{suite_id}/archive", response_model=SuiteOut)
def archive_suite(
    suite_id: int,
    reason: str = Query(default="", max_length=240),
    db: Session = Depends(get_db),
):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    if suite.archive_record is None:
        suite.archive_record = TestSuiteArchive(reason=reason.strip())
    elif reason.strip():
        suite.archive_record.reason = reason.strip()
    db.commit()
    db.refresh(suite)
    return serialize_suite(db, suite)


@router.post("/{suite_id}/restore", response_model=SuiteOut)
def restore_suite(suite_id: int, db: Session = Depends(get_db)):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    if suite.archive_record is not None:
        db.delete(suite.archive_record)
        db.commit()
        db.refresh(suite)
    return serialize_suite(db, suite)


@router.delete("/{suite_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_suite(suite_id: int, db: Session = Depends(get_db)):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    db.delete(suite)
    db.commit()



@router.post("/{suite_id}/duplicate", response_model=SuiteOut, status_code=status.HTTP_201_CREATED)
def duplicate_suite(suite_id: int, db: Session = Depends(get_db)):
    original = db.get(TestSuite, suite_id)
    if not original:
        raise HTTPException(404, "Test suite not found")

    duplicate = TestSuite(
        name=f"{original.name} (copy)",
        description=original.description,
        labels=original.labels,
    )
    for case in original.cases:
        duplicate.cases.append(TestCase(
            name=case.name,
            description=case.description,
            target_path=case.target_path,
            expected_status=case.expected_status,
        ))
    db.add(duplicate)
    db.commit()
    db.refresh(duplicate)
    return serialize_suite(db, duplicate)


@router.get("/{suite_id}/export/json")
def export_suite_json(suite_id: int, db: Session = Depends(get_db)):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    return {
        "format": "testpilot-suite-v1",
        "suite": {"name": suite.name, "description": suite.description, "labels": suite.labels},
        "cases": [
            {"name": case.name, "description": case.description,
             "target_path": case.target_path, "expected_status": case.expected_status}
            for case in suite.cases
        ],
    }


@router.post("/import/json", status_code=status.HTTP_201_CREATED)
def import_suite_json(payload: dict = Body(...), db: Session = Depends(get_db)):
    if payload.get("format") != "testpilot-suite-v1":
        raise HTTPException(422, "Unsupported suite backup format")
    try:
        suite_data = SuiteCreate(**payload.get("suite", {}))
        raw_cases = payload.get("cases")
        if not isinstance(raw_cases, list) or len(raw_cases) > 100:
            raise ValueError("Backup must contain between 0 and 100 cases")
        validated_cases = [
            CaseCreate(suite_id=1, **case) for case in raw_cases
        ]
    except Exception as exc:
        raise HTTPException(422, f"Invalid suite backup: {str(exc)}") from exc
    suite = TestSuite(**suite_data.model_dump())
    db.add(suite)
    db.flush()
    for case in validated_cases:
        values = case.model_dump()
        values["suite_id"] = suite.id
        db.add(TestCase(**values))
    db.commit()
    db.refresh(suite)
    return serialize_suite(db, suite)


@router.get("/{suite_id}/readiness")
def suite_readiness(suite_id: int, db: Session = Depends(get_db)):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    cases = db.scalars(select(TestCase).where(TestCase.suite_id == suite_id).order_by(TestCase.id)).all()
    path_counts = {}
    for case in cases:
        normalized = case.target_path.rstrip("/") or "/"
        path_counts[normalized] = path_counts.get(normalized, 0) + 1
    duplicate_paths = sorted(path for path, count in path_counts.items() if count > 1)
    has_descriptions = bool(cases) and all(bool(case.description.strip()) for case in cases)
    checks = [
        {"key": "has_cases", "passed": len(cases) > 0, "message": "Suite contains at least one test case." if cases else "Suite has no test cases."},
        {"key": "unique_paths", "passed": not duplicate_paths, "message": "Test paths are unique." if not duplicate_paths else "Duplicate target paths: " + ", ".join(duplicate_paths)},
        {"key": "descriptions", "passed": has_descriptions, "message": "Every test case has a description." if has_descriptions else "Some test cases are missing descriptions."},
    ]
    return {"suite_id": suite.id, "suite_name": suite.name, "ready": all(item["passed"] for item in checks), "case_count": len(cases), "checks": checks}


@router.get("/{suite_id}/export/playwright", response_class=PlainTextResponse)
def export_suite_playwright(suite_id: int, db: Session = Depends(get_db)):
    suite = db.get(TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    import json
    cases = db.scalars(select(TestCase).where(TestCase.suite_id == suite_id).order_by(TestCase.id)).all()
    lines = ["import { test, expect } from '@playwright/test';", "",
        f"const suiteName = {json.dumps(suite.name, ensure_ascii=True)};",
        "const baseUrl = process.env.TESTPILOT_BASE_URL || 'https://example.com';", "",
        "test.describe(suiteName, () => {"]
    for case in cases:
        lines.extend([f"  test({json.dumps(case.name, ensure_ascii=True)}, async ({{ page }}) => {{",
            f"    const target = new URL({json.dumps(case.target_path, ensure_ascii=True)}, baseUrl);",
            "    const response = await page.goto(target.toString());",
            f"    expect(response?.status()).toBe({case.expected_status});", "  });", ""])
    lines.append("});")
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="testpilot-suite-{suite_id}.spec.ts"'})
