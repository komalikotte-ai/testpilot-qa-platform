from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestRun, TestResult


def test_failure_fingerprints_group_volatile_values(client):
    db = SessionLocal()
    suite = TestSuite(name="Failure fingerprint suite")
    db.add(suite)
    db.flush()
    for index, message in enumerate((
        "Request to https://api.example.com/users/123 failed with code 500",
        "Request to https://api.example.com/users/456 failed with code 503",
    )):
        run = TestRun(
            suite_id=suite.id, target_url="https://example.com",
            status="completed_with_failures", total=1, passed=0, failed=1,
        )
        db.add(run)
        db.flush()
        db.add(TestResult(
            run_id=run.id, case_id=index + 1, case_name=f"API case {index + 1}",
            status="failed", expected_status=200, actual_status=500,
            duration_ms=10, error_message=message,
        ))
    db.commit()
    db.close()

    response = client.get("/api/v1/analytics/failure-fingerprints?minimum_occurrences=2")
    assert response.status_code == 200
    payload = response.json()
    assert payload["scanned_failures"] == 2
    assert len(payload["items"]) == 1
    assert payload["items"][0]["occurrences"] == 2
    assert payload["items"][0]["affected_cases"] == 2
    assert payload["items"][0]["affected_runs"] == 2


def test_failure_fingerprints_exclude_single_occurrences(client):
    response = client.get("/api/v1/analytics/failure-fingerprints?minimum_occurrences=5")
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["scanned_failures"] == 0
