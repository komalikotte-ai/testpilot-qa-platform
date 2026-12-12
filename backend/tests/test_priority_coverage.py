from app.db.session import SessionLocal
from app.models.entities import TestCase, TestResult, TestRun, TestSuite


def test_priority_coverage_highlights_untested_critical_cases(client):
    db = SessionLocal()
    suite = TestSuite(name="Priority coverage")
    db.add(suite)
    db.flush()
    critical = TestCase(suite_id=suite.id, name="Payment", target_path="/pay", expected_status=200)
    critical.priority = "critical"
    normal = TestCase(suite_id=suite.id, name="Footer", target_path="/", expected_status=200)
    normal.priority = "normal"
    db.add_all([critical, normal])
    db.flush()
    run = TestRun(suite_id=suite.id, target_url="https://example.com", status="completed", total=1, passed=1, failed=0)
    db.add(run)
    db.flush()
    db.add(TestResult(run_id=run.id, case_id=normal.id, case_name=normal.name, status="passed", expected_status=200, actual_status=200, duration_ms=20))
    db.commit()
    db.close()

    payload = client.get("/api/v1/analytics/priority-coverage").json()

    assert payload["summary"]["total_cases"] == 2
    assert payload["summary"]["tested_cases"] == 1
    assert payload["priorities"][0]["priority"] == "critical"
    assert payload["priorities"][0]["untested_cases"] == 1


def test_priority_coverage_can_be_scoped_to_one_suite(client):
    client.post("/api/v1/suites", json={"name": "Included"})
    client.post("/api/v1/suites", json={"name": "Other"})

    suites = client.get("/api/v1/suites").json()
    selected = suites[0]

    payload = client.get(f"/api/v1/analytics/priority-coverage?suite_id={selected['id']}").json()

    assert payload["suite_id"] == selected["id"]
    assert payload["summary"]["total_cases"] == 0
