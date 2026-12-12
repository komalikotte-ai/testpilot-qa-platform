from app.db.session import SessionLocal
from app.models.entities import (
    ExecutionAttempt,
    TestCase,
    TestResult,
    TestRun,
    TestSuite,
)


def _seed_failed_run():
    db = SessionLocal()
    suite = TestSuite(name="Retry policy suite")
    db.add(suite)
    db.flush()
    case = TestCase(
        suite_id=suite.id,
        name="Checkout endpoint",
        description="A case that can recover after a transient failure.",
        target_path="/checkout",
        expected_status=200,
    )
    db.add(case)
    db.flush()
    run = TestRun(
        suite_id=suite.id,
        target_url="https://example.com",
        status="completed_with_failures",
        total=1,
        passed=0,
        failed=1,
    )
    db.add(run)
    db.flush()
    db.add(TestResult(
        run_id=run.id,
        case_id=case.id,
        case_name=case.name,
        status="failed",
        actual_status=503,
        expected_status=200,
        duration_ms=12,
        error_message="temporary upstream failure",
    ))
    db.commit()
    values = (run.id, case.id)
    db.close()
    return values


def test_retry_policy_stops_after_case_recovers(client, monkeypatch):
    run_id, case_id = _seed_failed_run()
    outcomes = iter([
        {"case_id": case_id, "case_name": "Checkout endpoint", "status": "failed",
         "actual_status": 503, "expected_status": 200, "duration_ms": 10,
         "error_message": "temporary failure"},
        {"case_id": case_id, "case_name": "Checkout endpoint", "status": "passed",
         "actual_status": 200, "expected_status": 200, "duration_ms": 8,
         "error_message": ""},
    ])
    monkeypatch.setattr("app.api.routes.runs.execute_case", lambda case, target: next(outcomes))

    response = client.post(
        f"/api/v1/runs/{run_id}/retry-policy",
        json={"max_attempts": 4, "initial_delay_ms": 0, "backoff_multiplier": 2},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["run"]["status"] == "completed"
    assert payload["run"]["passed"] == 1
    assert payload["attempt_count"] == 2
    assert [item["status"] for item in payload["attempts"]] == ["failed", "passed"]
    assert [item["attempt_number"] for item in payload["attempts"]] == [1, 2]

    db = SessionLocal()
    persisted = db.query(ExecutionAttempt).filter_by(run_id=payload["run"]["id"]).all()
    assert len(persisted) == 2
    db.close()


def test_retry_policy_exhaustion_keeps_final_failure(client, monkeypatch):
    run_id, case_id = _seed_failed_run()
    monkeypatch.setattr(
        "app.api.routes.runs.execute_case",
        lambda case, target: {
            "case_id": case_id, "case_name": "Checkout endpoint", "status": "failed",
            "actual_status": 503, "expected_status": 200, "duration_ms": 9,
            "error_message": "upstream unavailable",
        },
    )

    response = client.post(
        f"/api/v1/runs/{run_id}/retry-policy",
        json={"max_attempts": 3},
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["attempt_count"] == 3
    assert payload["run"]["status"] == "completed_with_failures"
    assert payload["run"]["failed"] == 1
    assert [item["attempt_number"] for item in payload["attempts"]] == [1, 2, 3]


def test_retry_policy_rejects_unbounded_attempts(client):
    run_id, _ = _seed_failed_run()
    response = client.post(
        f"/api/v1/runs/{run_id}/retry-policy",
        json={"max_attempts": 6},
    )
    assert response.status_code == 422


def test_retry_policy_rejects_run_without_failures(client):
    db = SessionLocal()
    suite = TestSuite(name="Already green suite")
    db.add(suite)
    db.flush()
    run = TestRun(
        suite_id=suite.id,
        target_url="https://example.com",
        status="completed",
        total=0,
        passed=0,
        failed=0,
    )
    db.add(run)
    db.commit()
    run_id = run.id
    db.close()

    response = client.post(f"/api/v1/runs/{run_id}/retry-policy", json={"max_attempts": 2})
    assert response.status_code == 409
