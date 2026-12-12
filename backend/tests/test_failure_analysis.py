from datetime import datetime, timedelta, timezone

from app.db.session import SessionLocal
from app.models.entities import TestResult, TestRun, TestSuite
from app.services.failure_analysis import (
    build_failure_fingerprint,
    normalize_failure_message,
    redact_failure_message,
)


def test_fingerprint_ignores_volatile_ids_and_numbers():
    first = "Request 123 failed for id 123e4567-e89b-12d3-a456-426614174000"
    second = "Request 987 failed for id 987e6543-e21b-12d3-a456-426614174999"
    assert build_failure_fingerprint(first) == build_failure_fingerprint(second)


def test_failure_redaction_removes_common_credentials():
    message = "Authorization: Bearer abc123 token=private-value user=person@example.com"
    safe = redact_failure_message(message)
    assert "abc123" not in safe
    assert "private-value" not in safe
    assert "person@example.com" not in safe


def test_normalization_is_stable_and_non_empty():
    assert normalize_failure_message("  TIMEOUT  ") == "timeout"
    assert build_failure_fingerprint(None) == build_failure_fingerprint("Unspecified test failure")


def test_failure_fingerprint_endpoint_groups_and_filters(client):
    db = SessionLocal()
    try:
        suite = TestSuite(name="Fingerprint suite", description="API test")
        db.add(suite)
        db.flush()
        now = datetime.now(timezone.utc)
        for index, message in enumerate(
            ["Request 101 timed out", "Request 202 timed out", "Different database error"]
        ):
            run = TestRun(
                suite_id=suite.id,
                target_url="https://example.com",
                status="completed",
                total=1,
                passed=0,
                failed=1,
                started_at=now - timedelta(minutes=index),
            )
            db.add(run)
            db.flush()
            db.add(TestResult(
                run_id=run.id,
                case_id=index + 1,
                case_name=f"Case {index + 1}",
                status="failed",
                actual_status=None,
                expected_status=200,
                duration_ms=1000,
                error_message=message,
            ))
        db.commit()
        response = client.get(
            "/api/v1/analytics/failure-fingerprints",
            params={"days": 7, "minimum_occurrences": 2, "suite_id": suite.id},
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["scanned_failures"] == 3
        assert len(payload["items"]) == 1
        assert payload["items"][0]["occurrences"] == 2
        assert payload["items"][0]["affected_cases"] == 2
    finally:
        db.close()


def test_failure_fingerprint_endpoint_rejects_invalid_windows(client):
    response = client.get("/api/v1/analytics/failure-fingerprints?days=0")
    assert response.status_code == 422
