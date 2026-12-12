def _create_case(client):
    suite_response = client.post(
        "/api/v1/suites",
        json={"name": "Versioned suite", "description": "Version history tests"},
    )
    assert suite_response.status_code == 201
    suite_id = suite_response.json()["id"]
    case_response = client.post(
        "/api/v1/cases",
        json={
            "suite_id": suite_id,
            "name": "Checkout",
            "description": "Initial description",
            "target_path": "/checkout",
            "expected_status": 200,
        },
    )
    assert case_response.status_code == 201
    return case_response.json()["id"]


def test_case_updates_create_immutable_versions(client):
    case_id = _create_case(client)

    update = client.patch(
        f"/api/v1/cases/{case_id}",
        json={"name": "Checkout happy path", "expected_status": 201},
    )
    assert update.status_code == 200

    history = client.get(f"/api/v1/cases/{case_id}/versions")
    assert history.status_code == 200
    items = history.json()["items"]
    assert [item["version_number"] for item in items] == [2, 1]
    assert items[0]["name"] == "Checkout happy path"
    assert items[0]["expected_status"] == 201
    assert items[1]["name"] == "Checkout"
    assert items[1]["expected_status"] == 200


def test_restoring_a_version_creates_a_new_version_without_rewriting_history(client):
    case_id = _create_case(client)
    client.patch(f"/api/v1/cases/{case_id}", json={"target_path": "/checkout/new"})

    restored = client.post(
        f"/api/v1/cases/{case_id}/versions/1/restore",
        json={"change_reason": "Revert endpoint change"},
    )
    assert restored.status_code == 200
    assert restored.json()["version_number"] == 3
    assert restored.json()["target_path"] == "/checkout"
    assert restored.json()["change_reason"] == "Revert endpoint change"

    current = client.get(f"/api/v1/cases/{case_id}")
    # The API exposes cases through the list and update endpoints; confirm the
    # restored state via a filtered list rather than relying on a detail route.
    listing = client.get("/api/v1/cases", params={"search": "Checkout"})
    assert listing.status_code == 200
    assert listing.json()[0]["target_path"] == "/checkout"

    original = client.get(f"/api/v1/cases/{case_id}/versions/1")
    assert original.status_code == 200
    assert original.json()["target_path"] == "/checkout"


def test_unchanged_case_update_does_not_create_duplicate_version(client):
    case_id = _create_case(client)
    response = client.patch(f"/api/v1/cases/{case_id}", json={"name": "Checkout"})
    assert response.status_code == 200

    history = client.get(f"/api/v1/cases/{case_id}/versions")
    assert [item["version_number"] for item in history.json()["items"]] == [1]


def test_case_version_history_is_paginated_and_missing_versions_are_404(client):
    case_id = _create_case(client)
    client.patch(f"/api/v1/cases/{case_id}", json={"name": "Checkout v2"})
    client.patch(f"/api/v1/cases/{case_id}", json={"name": "Checkout v3"})

    page = client.get(f"/api/v1/cases/{case_id}/versions", params={"limit": 2, "offset": 1})
    assert page.status_code == 200
    assert len(page.json()["items"]) == 2
    assert page.json()["offset"] == 1

    assert client.get(f"/api/v1/cases/{case_id}/versions/999").status_code == 404
