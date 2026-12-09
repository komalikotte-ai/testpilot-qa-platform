from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestRun, TestResult


def test_case_duration_percentiles_report_nearest_rank_values(client):
    db = SessionLocal()
    suite = TestSuite(name="Duration percentile suite")
    db.add(suite)
    db.flush()
    run = TestRun(suite_id=suite.id, target_url="https://example.com", status="completed", total=5, passed=5, failed=0)
    db.add(run)
    db.flush()
    for duration in (10, 20, 30, 40, 100):
        db.add(TestResult(
            run_id=run.id, case_id=77, case_name="Checkout",
            status="passed", expected_status=200, actual_status=200, duration_ms=duration,
        ))
    db.commit()
    db.close()

    response = client.get("/api/v1/analytics/case-duration-percentiles?minimum_samples=5")
    assert response.status_code == 200
    row = response.json()[0]
    assert row["sample_count"] == 5
    assert row["median_duration_ms"] == 30
    assert row["p90_duration_ms"] == 100
    assert row["p95_duration_ms"] == 100


def test_case_duration_percentiles_exclude_insufficient_samples(client):
    response = client.get("/api/v1/analytics/case-duration-percentiles?minimum_samples=10")
    assert response.status_code == 200
    assert response.json() == []
