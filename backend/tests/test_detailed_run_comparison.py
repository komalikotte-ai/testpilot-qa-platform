from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestRun, TestResult


def test_detailed_run_comparison_classifies_case_transitions(client):
    db = SessionLocal()
    suite = TestSuite(name="Detailed comparison")
    db.add(suite)
    db.flush()
    runs = []
    for passed, failed in ((1, 2), (2, 1)):
        run = TestRun(suite_id=suite.id, target_url="https://example.com", status="completed",
                      total=3, passed=passed, failed=failed)
        db.add(run)
        db.flush()
        runs.append(run)
    first, second = runs
    records = [
        (first, 1, "Home", "passed", 100), (second, 1, "Home", "failed", 150),
        (first, 2, "Login", "failed", 200), (second, 2, "Login", "passed", 180),
        (first, 3, "Legacy", "failed", 90), (second, 4, "New case", "passed", 80),
    ]
    for run, case_id, name, status, duration in records:
        db.add(TestResult(run_id=run.id, case_id=case_id, case_name=name, status=status,
                          expected_status=200, actual_status=200 if status == "passed" else 500,
                          duration_ms=duration, error_message=""))
    first_id, second_id = first.id, second.id
    db.commit()
    db.close()

    response = client.get(f"/api/v1/runs/compare-detailed?first_run_id={first_id}&second_run_id={second_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["summary"] == {"regressed": 1, "recovered": 1, "unchanged": 0, "newly_included": 1, "removed": 1}
    by_id = {item["case_id"]: item for item in data["cases"]}
    assert by_id[1]["duration_delta_ms"] == 50
    assert by_id[2]["category"] == "recovered"


def test_detailed_run_comparison_validates_run_ids(client):
    assert client.get("/api/v1/runs/compare-detailed?first_run_id=1&second_run_id=1").status_code == 422
    assert client.get("/api/v1/runs/compare-detailed?first_run_id=1&second_run_id=2").status_code == 404
