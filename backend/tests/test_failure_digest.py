from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.entities import TestResult, TestRun, TestSuite


def _failure(db, suite_id, case_id, message, days_ago):
    run = TestRun(
        suite_id=suite_id,
        target_url="https://example.com",
        status="completed",
        total=1,
        passed=0,
        failed=1,
        started_at=datetime.now(timezone.utc) - timedelta(days=days_ago),
    )
    db.add(run)
    db.flush()
    db.add(TestResult(
        run_id=run.id,
        case_id=case_id,
        case_name=f"Case {case_id}",
        status="failed",
        expected_status=200,
        actual_status=500,
        duration_ms=10,
        error_message=message,
    ))


def test_failure_digest_groups_volatile_values(client):
    db = SessionLocal()
    suite = TestSuite(name="Digest")
    db.add(suite)
    db.flush()
    _failure(db, suite.id, 1, "HTTP 500 at https://api.example.com/orders/123", 1)
    _failure(db, suite.id, 2, "HTTP 500 at https://api.example.com/orders/987", 2)
    db.commit()
    db.close()

    payload = client.get("/api/v1/analytics/failure-digest?minimum_occurrences=2").json()

    assert payload["total_fingerprints"] == 1
    assert payload["items"][0]["occurrences"] == 2
    assert payload["items"][0]["affected_cases"] == 2
    assert payload["items"][0]["affected_runs"] == 2


def test_failure_digest_excludes_records_outside_lookback(client):
    db = SessionLocal()
    suite = TestSuite(name="Digest window")
    db.add(suite)
    db.flush()
    _failure(db, suite.id, 1, "Old timeout", 45)
    _failure(db, suite.id, 2, "Old timeout", 46)
    db.commit()
    db.close()

    payload = client.get("/api/v1/analytics/failure-digest?days=30").json()

    assert payload["total_fingerprints"] == 0


def test_failure_digest_validates_window_and_limits(client):
    assert client.get("/api/v1/analytics/failure-digest?days=0").status_code == 422
    assert client.get("/api/v1/analytics/failure-digest?limit=0").status_code == 422
    assert client.get("/api/v1/analytics/failure-digest?minimum_occurrences=0").status_code == 422
