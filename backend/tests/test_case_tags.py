from app.db.session import SessionLocal
from app.models.entities import TestCase, TestSuite


def _create_cases():
    db = SessionLocal()
    suite = TestSuite(name="Tagged regression suite")
    db.add(suite)
    db.flush()
    first = TestCase(
        suite_id=suite.id, name="Checkout happy path",
        description="Successful checkout", target_path="/checkout", expected_status=200,
    )
    second = TestCase(
        suite_id=suite.id, name="Login validation",
        description="Invalid credentials", target_path="/login", expected_status=401,
    )
    db.add_all([first, second])
    db.commit()
    result = (suite.id, first.id, second.id)
    db.close()
    return result


def test_case_tags_are_normalized_deduplicated_and_filterable(client):
    suite_id, first_id, second_id = _create_cases()

    updated = client.put(
        f"/api/v1/cases/{first_id}/tags",
        json={"tags": [" Smoke ", "CRITICAL", "smoke", "checkout-flow"]},
    )
    assert updated.status_code == 200
    assert updated.json()["tags"] == ["checkout-flow", "critical", "smoke"]
    assert updated.json()["count"] == 3

    listed = client.get(f"/api/v1/cases/{first_id}/tags")
    assert listed.status_code == 200
    assert listed.json()["tags"] == ["checkout-flow", "critical", "smoke"]

    filtered = client.get("/api/v1/cases", params={"suite_id": suite_id, "tag": "CRITICAL"})
    assert filtered.status_code == 200
    assert [item["id"] for item in filtered.json()] == [first_id]

    other = client.get("/api/v1/cases", params={"suite_id": suite_id, "tag": "smoke"})
    assert [item["id"] for item in other.json()] == [first_id]


def test_case_tags_can_be_cleared(client):
    _, case_id, _ = _create_cases()
    client.put(f"/api/v1/cases/{case_id}/tags", json={"tags": ["smoke"]})

    response = client.put(f"/api/v1/cases/{case_id}/tags", json={"tags": []})

    assert response.status_code == 200
    assert response.json()["tags"] == []
    assert client.get(f"/api/v1/cases/{case_id}/tags").json()["tags"] == []


def test_case_tags_reject_unsupported_characters(client):
    _, case_id, _ = _create_cases()

    response = client.put(
        f"/api/v1/cases/{case_id}/tags",
        json={"tags": ["release candidate"]},
    )

    assert response.status_code == 422


def test_case_tags_return_not_found_for_unknown_case(client):
    assert client.get("/api/v1/cases/99999/tags").status_code == 404
    assert client.put("/api/v1/cases/99999/tags", json={"tags": ["smoke"]}).status_code == 404
