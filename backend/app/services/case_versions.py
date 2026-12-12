"""Version-history helpers for immutable test case definition snapshots."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import TestCase, TestCaseVersion


SNAPSHOT_FIELDS = ("name", "description", "target_path", "expected_status")


def latest_case_version_number(db: Session, case_id: int) -> int:
    """Return the latest persisted version number, or zero for an unversioned case."""
    return db.scalar(
        select(func.max(TestCaseVersion.version_number)).where(
            TestCaseVersion.case_id == case_id
        )
    ) or 0


def record_case_version(
    db: Session,
    case: TestCase,
    *,
    change_reason: str = "",
) -> TestCaseVersion:
    """Persist the current case definition as the next immutable version."""
    version = TestCaseVersion(
        case_id=case.id,
        version_number=latest_case_version_number(db, case.id) + 1,
        name=case.name,
        description=case.description or "",
        target_path=case.target_path,
        expected_status=case.expected_status,
        change_reason=change_reason.strip()[:300],
    )
    db.add(version)
    return version


def case_version_payload(version: TestCaseVersion) -> dict:
    """Serialize a snapshot without exposing internal database identifiers."""
    return {
        "version_number": version.version_number,
        "name": version.name,
        "description": version.description,
        "target_path": version.target_path,
        "expected_status": version.expected_status,
        "change_reason": version.change_reason,
        "created_at": version.created_at,
    }
