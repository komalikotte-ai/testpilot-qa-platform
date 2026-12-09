from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestCase, TestRun, TestResult, TestAttempt


def test_retry_failed_records_each_attempt_and_stops_after_pass(client, monkeypatch):
    from app.api.routes import runs as runs_routes
    db = SessionLocal()
    suite = TestSuite(name="Retry attempts")
    db.add(suite)
    db.flush()
    case = TestCase(suite_id=suite.id, name="Intermittent", description="",
                    target_path="/health", expected_status=200)
    db.add(case)
    db.flush()
    original = TestRun(suite_id=suite.id, target_url="https://example.com",
                       status="completed_with_failures", total=1, passed=0, failed=1)
    db.add(original)
    db.flush()
    db.add(TestResult(run_id=original.id, case_id=case.id, case_name=case.name,
                      status="failed", actual_status=500, expected_status=200,
                      duration_ms=15, error_message="temporary failure"))
    original_id = original.id
    case_id = case.id
    case_name = case.name
    db.commit()
    db.close()

    outcomes = iter([
        {"case_id": case_id, "case_name": case_name, "status": "failed", "actual_status": 503,
         "expected_status": 200, "duration_ms": 11, "error_message": "service unavailable"},
        {"case_id": case_id, "case_name": case_name, "status": "passed", "actual_status": 200,
         "expected_status": 200, "duration_ms": 9, "error_message": ""},
    ])
    monkeypatch.setattr(runs_routes, "execute_case", lambda case, target: next(outcomes))
    response = client.post(f"/api/v1/runs/{original_id}/retry-failed-with-attempts?max_attempts=4")
    assert response.status_code == 200
    payload = response.json()
    assert [item["status"] for item in payload["attempts"]] == ["failed", "passed"]
    assert [item["attempt_number"] for item in payload["attempts"]] == [1, 2]
    assert payload["run"]["passed"] == 1
    assert payload["run"]["failed"] == 0

    history = client.get(f"/api/v1/runs/{payload['run']['id']}/attempts")
    assert history.status_code == 200
    assert len(history.json()) == 2


def test_retry_failed_validates_attempt_limit_and_missing_run(client):
    assert client.post("/api/v1/runs/999/retry-failed-with-attempts?max_attempts=0").status_code == 422
    assert client.post("/api/v1/runs/999/retry-failed-with-attempts").status_code == 404


def test_retry_failed_rejects_runs_without_failures(client):
    db = SessionLocal()
    suite = TestSuite(name="No retries")
    db.add(suite)
    db.flush()
    run = TestRun(suite_id=suite.id, target_url="https://example.com", status="completed",
                  total=0, passed=0, failed=0)
    db.add(run)
    db.commit()
    run_id = run.id
    db.close()
    response = client.post(f"/api/v1/runs/{run_id}/retry-failed-with-attempts")
    assert response.status_code == 409
