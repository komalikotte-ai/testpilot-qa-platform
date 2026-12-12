from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestRun


def test_suite_latest_runs_include_suites_without_execution_history(client):
    db = SessionLocal()
    never_run = TestSuite(name="Never executed suite")
    executed = TestSuite(name="Executed suite")
    db.add_all([never_run, executed])
    db.flush()
    first = TestRun(
        suite_id=executed.id, target_url="https://example.com",
        status="completed", total=1, passed=1, failed=0,
    )
    second = TestRun(
        suite_id=executed.id, target_url="https://example.com",
        status="completed_with_failures", total=2, passed=1, failed=1,
    )
    db.add_all([first, second])
    db.commit()
    expected_latest_run_id = second.id
    db.close()

    response = client.get("/api/v1/analytics/suite-latest-runs")
    assert response.status_code == 200
    rows = {row["suite_name"]: row for row in response.json()}
    assert rows["Never executed suite"]["latest_run"] is None
    latest = rows["Executed suite"]["latest_run"]
    assert latest["run_id"] == expected_latest_run_id
    assert latest["failed"] == 1
    assert latest["pass_rate"] == 50
