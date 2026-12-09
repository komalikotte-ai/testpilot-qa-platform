from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestCase


def test_case_tags_normalize_filter_update_and_duplicate(client):
    suite = client.post("/api/v1/suites", json={"name": "Tag suite", "description": ""}).json()
    created = client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Tagged endpoint", "target_path": "/tagged",
        "tags": [" Smoke ", "API", "smoke"]
    })
    assert created.status_code == 201
    case_id = created.json()["id"]
    assert created.json()["tags"] == ["api", "smoke"]

    filtered = client.get(f"/api/v1/cases?suite_id={suite['id']}&tag=smoke")
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["id"] == case_id

    updated = client.patch(f"/api/v1/cases/{case_id}", json={"tags": ["regression"]})
    assert updated.status_code == 200
    assert updated.json()["tags"] == ["regression"]

    duplicate = client.post(f"/api/v1/cases/{case_id}/duplicate")
    assert duplicate.status_code == 201
    assert duplicate.json()["tags"] == ["regression"]


def test_case_tags_validate_count_and_length(client):
    suite = client.post("/api/v1/suites", json={"name": "Tag validation", "description": ""}).json()
    too_many = client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Too many tags", "target_path": "/many",
        "tags": [f"tag-{index}" for index in range(21)]
    })
    assert too_many.status_code == 422
