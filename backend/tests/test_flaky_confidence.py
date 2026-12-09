from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestRun, TestResult
from app.api.routes.reliability import wilson_interval


def test_wilson_interval_handles_small_samples_and_bounds():
    lower, upper = wilson_interval(1, 2)
    assert 0 <= lower < 50 < upper <= 100
    assert wilson_interval(0, 0) == (0.0, 0.0)


def test_flaky_confidence_reports_interval_and_minimum_sample_filter(client):
    db = SessionLocal()
    suite = TestSuite(name="Confidence suite")
    db.add(suite)
    db.flush()
    for index, status in enumerate(("passed", "passed", "passed", "failed", "failed", "passed")):
        run = TestRun(suite_id=suite.id, target_url="https://example.com", status="completed",
                      total=1, passed=int(status == "passed"), failed=int(status == "failed"))
        db.add(run)
        db.flush()
        db.add(TestResult(run_id=run.id, case_id=9001, case_name="Intermittent endpoint",
                          status=status, expected_status=200, actual_status=200 if status == "passed" else 500,
                          duration_ms=10, error_message=""))
    db.commit()
    db.close()

    response = client.get("/api/v1/reliability/flaky-confidence?minimum_runs=5")
    assert response.status_code == 200
    item = response.json()[0]
    assert item["runs_observed"] == 6
    assert item["flaky_rate"] == 33.33
    assert item["lower_bound"] < item["flaky_rate"] < item["upper_bound"]
    assert client.get("/api/v1/reliability/flaky-confidence?minimum_runs=7").json() == []


def test_flaky_confidence_rejects_invalid_sample_threshold(client):
    assert client.get("/api/v1/reliability/flaky-confidence?minimum_runs=1").status_code == 422
