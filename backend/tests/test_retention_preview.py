from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.entities import TestResult, TestRun, TestSuite


def _run(db, suite_id, started_at, status="completed"):
    run = TestRun(
        suite_id=suite_id,
        target_url="https://example.com",
        status=status,
        total=1,
        passed=1,
        failed=0,
        started_at=started_at,
    )
    db.add(run)
    db.flush()
    db.add(TestResult(
        run_id=run.id,
        case_id=1,
        case_name="Homepage",
        status="passed",
        expected_status=200,
        actual_status=200,
        duration_ms=50,
    ))
    return run


def test_retention_preview_counts_only_old_completed_runs(client):
    db = SessionLocal()
    suite = TestSuite(name="Retention suite")
    db.add(suite)
    db.flush()
    _run(db, suite.id, datetime.now(timezone.utc) - timedelta(days=120))
    _run(db, suite.id, datetime.now(timezone.utc) - timedelta(days=10))
    _run(db, suite.id, datetime.now(timezone.utc) - timedelta(days=150), status="running")
    db.commit()
    db.close()

    response = client.get("/api/v1/operations/retention-preview?older_than_days=90")

    assert response.status_code == 200
    payload = response.json()
    assert payload["deletion_performed"] is False
    assert payload["summary"] == {"eligible_runs": 1, "eligible_results": 1}
    assert payload["suites"][0]["eligible_runs"] == 1


def test_retention_preview_validates_minimum_retention_window(client):
    assert client.get("/api/v1/operations/retention-preview?older_than_days=1").status_code == 422
