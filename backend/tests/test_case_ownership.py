from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestCase


def test_case_owner_assignment_update_and_removal(client):
    db = SessionLocal()
    suite = TestSuite(name="Ownership")
    db.add(suite)
    db.flush()
    case = TestCase(suite_id=suite.id, name="Owned case", description="",
                    target_path="/health", expected_status=200)
    db.add(case)
    db.commit()
    case_id = case.id
    db.close()

    assigned = client.put(f"/api/v1/cases/{case_id}/owner", json={"owner": "  qa-team "})
    assert assigned.status_code == 200
    assert assigned.json()["owner"] == "qa-team"

    updated = client.put(f"/api/v1/cases/{case_id}/owner", json={"owner": "backend-team"})
    assert updated.status_code == 200
    assert updated.json()["owner"] == "backend-team"
    assert client.get(f"/api/v1/cases/{case_id}/owner").json()["owner"] == "backend-team"

    assert client.delete(f"/api/v1/cases/{case_id}/owner").status_code == 204
    assert client.get(f"/api/v1/cases/{case_id}/owner").json()["owner"] is None


def test_case_owner_validates_blank_and_missing_case(client):
    assert client.put("/api/v1/cases/999/owner", json={"owner": "team"}).status_code == 404
    assert client.put("/api/v1/cases/999/owner", json={"owner": " "}).status_code == 422
    assert client.get("/api/v1/cases/999/owner").status_code == 404
