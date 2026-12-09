from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestRun, TestResult


def test_suite_run_duration_statistics_aggregate_case_durations(client):
    db = SessionLocal()
    suite = TestSuite(name="Suite duration statistics")
    db.add(suite)
    db.flush()
    for duration in (120, 380):
        run = TestRun(
            suite_id=suite.id, target_url="https://example.com",
            status="completed", total=1, passed=1, failed=0,
        )
        db.add(run)
        db.flush()
        db.add(TestResult(
            run_id=run.id, case_id=1, case_name="Home",
            status="passed", expected_status=200, actual_status=200,
            duration_ms=duration,
        ))
    db.commit()
    db.close()

    response = client.get("/api/v1/analytics/suite-run-duration-statistics?minimum_runs=2")
    assert response.status_code == 200
    row = next(item for item in response.json() if item["suite_name"] == "Suite duration statistics")
    assert row["runs_measured"] == 2
    assert row["minimum_duration_ms"] == 120
    assert row["median_duration_ms"] == 120
    assert row["p90_duration_ms"] == 380
    assert row["average_duration_ms"] == 250


def test_suite_run_duration_statistics_apply_minimum_run_threshold(client):
    response = client.get("/api/v1/analytics/suite-run-duration-statistics?minimum_runs=20")
    assert response.status_code == 200
    assert response.json() == []
