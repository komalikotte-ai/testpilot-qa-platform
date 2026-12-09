from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestCase, TestRun, TestResult
from app.api.routes import runs as runs_routes


def test_case_priority_defaults_to_normal_and_can_be_updated(client):
    suite = client.post("/api/v1/suites", json={"name": "Priority suite", "description": ""}).json()
    created = client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Critical endpoint", "target_path": "/critical",
        "expected_status": 200, "priority": "critical"
    })
    assert created.status_code == 201
    case_id = created.json()["id"]
    assert created.json()["priority"] == "critical"

    updated = client.patch(f"/api/v1/cases/{case_id}", json={"priority": "low"})
    assert updated.status_code == 200
    assert updated.json()["priority"] == "low"

    default_case = client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Default endpoint", "target_path": "/default"
    })
    assert default_case.json()["priority"] == "normal"


def test_case_priority_validation(client):
    suite = client.post("/api/v1/suites", json={"name": "Priority validation", "description": ""}).json()
    response = client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Invalid priority", "target_path": "/invalid",
        "priority": "urgent"
    })
    assert response.status_code == 422


def test_suite_execution_runs_cases_by_priority(client, monkeypatch):
    suite = client.post("/api/v1/suites", json={"name": "Priority execution", "description": ""}).json()
    ids = {}
    for name, priority in (("Low case", "low"), ("Critical case", "critical"), ("High case", "high"), ("Normal case", "normal")):
        response = client.post("/api/v1/cases", json={
            "suite_id": suite["id"], "name": name, "target_path": "/" + name.split()[0].lower(),
            "priority": priority
        })
        ids[priority] = response.json()["id"]

    observed = []
    def fake_execute(case, target):
        observed.append(case.id)
        return {"case_id": case.id, "case_name": case.name, "status": "passed",
                "actual_status": 200, "expected_status": 200, "duration_ms": 1, "error_message": ""}
    monkeypatch.setattr(runs_routes, "execute_case", fake_execute)
    result = client.post(f"/api/v1/suites/{suite['id']}/runs", json={"target_url": "https://example.com"})
    assert result.status_code == 201
    assert observed == [ids["critical"], ids["high"], ids["normal"], ids["low"]]
