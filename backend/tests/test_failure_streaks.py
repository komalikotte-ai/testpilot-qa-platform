from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestRun, TestResult


def test_failure_streak_counts_only_consecutive_latest_failures(client):
    db = SessionLocal()
    suite = TestSuite(name="Failure streak suite")
    db.add(suite)
    db.flush()
    for status in ("passed", "failed", "failed"):
        run = TestRun(
            suite_id=suite.id, target_url="https://example.com",
            status="completed_with_failures" if status == "failed" else "completed",
            total=1, passed=1 if status == "passed" else 0, failed=1 if status == "failed" else 0,
        )
        db.add(run)
        db.flush()
        db.add(TestResult(
            run_id=run.id, case_id=880, case_name="Checkout",
            status=status, expected_status=200, actual_status=500 if status == "failed" else 200,
            duration_ms=10, error_message="checkout failed" if status == "failed" else "",
        ))
    db.commit()
    db.close()

    response = client.get("/api/v1/analytics/failure-streaks")
    assert response.status_code == 200
    assert response.json()[0]["case_id"] == 880
    assert response.json()[0]["consecutive_failures"] == 2


def test_failure_streak_resets_when_latest_result_passes(client):
    db = SessionLocal()
    suite = TestSuite(name="Reset streak suite")
    db.add(suite)
    db.flush()
    for status in ("failed", "passed"):
        run = TestRun(
            suite_id=suite.id, target_url="https://example.com",
            status="completed", total=1, passed=1 if status == "passed" else 0,
            failed=1 if status == "failed" else 0,
        )
        db.add(run)
        db.flush()
        db.add(TestResult(
            run_id=run.id, case_id=890, case_name="Login",
            status=status, expected_status=200, actual_status=200, duration_ms=10,
        ))
    db.commit()
    db.close()

    response = client.get("/api/v1/analytics/failure-streaks")
    assert response.status_code == 200
    assert all(item["case_id"] != 890 for item in response.json())
