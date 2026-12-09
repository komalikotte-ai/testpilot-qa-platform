def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_create_suite_and_case(client):
    suite_response = client.post("/api/v1/suites", json={
        "name": "Website smoke tests",
        "description": "Basic availability checks",
    })
    assert suite_response.status_code == 201
    suite = suite_response.json()
    assert suite["case_count"] == 0

    case_response = client.post("/api/v1/cases", json={
        "suite_id": suite["id"],
        "name": "Homepage responds",
        "description": "Check homepage returns HTTP 200",
        "target_path": "/",
        "expected_status": 200,
    })
    assert case_response.status_code == 201
    assert case_response.json()["suite_id"] == suite["id"]

    listed = client.get(f"/api/v1/cases?suite_id={suite['id']}")
    assert listed.status_code == 200
    assert len(listed.json()) == 1


def test_case_requires_existing_suite(client):
    response = client.post("/api/v1/cases", json={
        "suite_id": 999,
        "name": "Missing suite case",
        "target_path": "/",
        "expected_status": 200,
    })
    assert response.status_code == 404


def test_invalid_case_path(client):
    suite = client.post("/api/v1/suites", json={"name": "Valid suite"}).json()
    response = client.post("/api/v1/cases", json={
        "suite_id": suite["id"],
        "name": "Invalid path",
        "target_path": "https://example.com",
        "expected_status": 200,
    })
    assert response.status_code == 422


def test_update_and_delete_suite(client):
    suite = client.post("/api/v1/suites", json={"name": "Old name"}).json()
    updated = client.patch(f"/api/v1/suites/{suite['id']}", json={"name": "New name"})
    assert updated.status_code == 200
    assert updated.json()["name"] == "New name"
    deleted = client.delete(f"/api/v1/suites/{suite['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/suites/{suite['id']}").status_code == 404


def test_suite_list_supports_limit_and_offset(client):
    for name in ("First suite", "Second suite", "Third suite"):
        response = client.post("/api/v1/suites", json={"name": name})
        assert response.status_code == 201

    first_page = client.get("/api/v1/suites?limit=2&offset=0")
    second_page = client.get("/api/v1/suites?limit=2&offset=2")

    assert first_page.status_code == 200
    assert second_page.status_code == 200
    assert [suite["name"] for suite in first_page.json()] == ["Third suite", "Second suite"]
    assert [suite["name"] for suite in second_page.json()] == ["First suite"]


def test_case_list_paginates_after_applying_suite_filter(client):
    suite = client.post("/api/v1/suites", json={"name": "Paginated cases"}).json()
    for name in ("Case one", "Case two", "Case three"):
        response = client.post("/api/v1/cases", json={
            "suite_id": suite["id"],
            "name": name,
            "target_path": "/",
            "expected_status": 200,
        })
        assert response.status_code == 201

    response = client.get(f"/api/v1/cases?suite_id={suite['id']}&limit=1&offset=1")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Case two"


def test_run_history_supports_limit_and_offset(client):
    suite = client.post("/api/v1/suites", json={"name": "Empty execution suite"}).json()
    for _ in range(3):
        response = client.post(
            f"/api/v1/suites/{suite['id']}/runs",
            json={"target_url": "https://example.com"},
        )
        assert response.status_code == 201

    first_page = client.get("/api/v1/runs?limit=2&offset=0")
    second_page = client.get("/api/v1/runs?limit=2&offset=2")

    assert first_page.status_code == 200
    assert second_page.status_code == 200
    assert len(first_page.json()) == 2
    assert len(second_page.json()) == 1
    assert first_page.json()[0]["id"] > second_page.json()[0]["id"]


def test_collection_pagination_rejects_invalid_bounds(client):
    assert client.get("/api/v1/suites?limit=0").status_code == 422
    assert client.get("/api/v1/cases?offset=-1").status_code == 422
    assert client.get("/api/v1/runs?limit=101").status_code == 422



def test_case_search_matches_name_description_and_path(client):
    suite = client.post("/api/v1/suites", json={"name": "Search suite"}).json()
    examples = [
        {"name": "Login page", "description": "Authentication screen", "target_path": "/login", "expected_status": 200},
        {"name": "Checkout page", "description": "Payment flow", "target_path": "/checkout", "expected_status": 201},
        {"name": "Profile endpoint", "description": "User account", "target_path": "/profile", "expected_status": 200},
    ]
    for case in examples:
        response = client.post("/api/v1/cases", json={"suite_id": suite["id"], **case})
        assert response.status_code == 201

    by_name = client.get(f"/api/v1/cases?suite_id={suite['id']}&search=LOGIN")
    by_description = client.get(f"/api/v1/cases?suite_id={suite['id']}&search=payment")
    by_path = client.get(f"/api/v1/cases?suite_id={suite['id']}&search=/profile")
    assert [item["name"] for item in by_name.json()] == ["Login page"]
    assert [item["name"] for item in by_description.json()] == ["Checkout page"]
    assert [item["name"] for item in by_path.json()] == ["Profile endpoint"]


def test_case_filter_by_expected_status_combines_with_search_and_pagination(client):
    suite = client.post("/api/v1/suites", json={"name": "Status filter suite"}).json()
    for name, status_code in (("Home", 200), ("Login", 200), ("Checkout", 201)):
        client.post("/api/v1/cases", json={
            "suite_id": suite["id"], "name": name, "target_path": "/", "expected_status": status_code,
        })

    response = client.get(
        f"/api/v1/cases?suite_id={suite['id']}&search=o&expected_status=200&limit=1&offset=0"
    )
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Login"


def test_case_search_rejects_invalid_expected_status(client):
    assert client.get("/api/v1/cases?expected_status=99").status_code == 422



def test_update_case_changes_all_editable_fields(client):
    suite = client.post("/api/v1/suites", json={"name": "Editable cases"}).json()
    case = client.post("/api/v1/cases", json={
        "suite_id": suite["id"],
        "name": "Original case",
        "description": "Original description",
        "target_path": "/old",
        "expected_status": 200,
    }).json()

    response = client.patch(f"/api/v1/cases/{case['id']}", json={
        "name": "Updated case",
        "description": "Updated description",
        "target_path": "/new",
        "expected_status": 201,
    })

    assert response.status_code == 200
    assert response.json()["name"] == "Updated case"
    assert response.json()["description"] == "Updated description"
    assert response.json()["target_path"] == "/new"
    assert response.json()["expected_status"] == 201


def test_update_case_rejects_invalid_status_and_missing_case(client):
    suite = client.post("/api/v1/suites", json={"name": "Validation suite"}).json()
    case = client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Valid case", "target_path": "/", "expected_status": 200,
    }).json()
    assert client.patch(f"/api/v1/cases/{case['id']}", json={"expected_status": 99}).status_code == 422
    assert client.patch("/api/v1/cases/999", json={"name": "Unknown"}).status_code == 404



def test_update_suite_changes_name_and_description(client):
    suite = client.post("/api/v1/suites", json={
        "name": "Original suite", "description": "Original description",
    }).json()
    response = client.patch(f"/api/v1/suites/{suite['id']}", json={
        "name": "Updated suite", "description": "Updated description",
    })
    assert response.status_code == 200
    assert response.json()["name"] == "Updated suite"
    assert response.json()["description"] == "Updated description"


def test_update_suite_rejects_invalid_name_and_missing_suite(client):
    suite = client.post("/api/v1/suites", json={"name": "Valid suite"}).json()
    assert client.patch(f"/api/v1/suites/{suite['id']}", json={"name": "x"}).status_code == 422
    assert client.patch("/api/v1/suites/999", json={"name": "Missing"}).status_code == 404



def test_duplicate_suite_copies_case_definitions_without_copying_runs(client):
    suite = client.post("/api/v1/suites", json={
        "name": "Checkout", "description": "Checkout regression checks",
    }).json()
    client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Cart loads", "description": "Cart screen",
        "target_path": "/cart", "expected_status": 200,
    })
    client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Payment submits", "target_path": "/pay",
        "expected_status": 201,
    })

    response = client.post(f"/api/v1/suites/{suite['id']}/duplicate")
    assert response.status_code == 201
    duplicate = response.json()
    assert duplicate["name"] == "Checkout (copy)"
    assert duplicate["description"] == "Checkout regression checks"
    assert duplicate["case_count"] == 2

    copied_cases = client.get(f"/api/v1/cases?suite_id={duplicate['id']}")
    assert [case["name"] for case in copied_cases.json()] == ["Payment submits", "Cart loads"]
    assert client.get("/api/v1/runs").json() == []


def test_duplicate_suite_returns_not_found_for_unknown_suite(client):
    assert client.post("/api/v1/suites/999/duplicate").status_code == 404



def test_run_history_filters_by_suite_and_status(client):
    first = client.post("/api/v1/suites", json={"name": "First run suite"}).json()
    second = client.post("/api/v1/suites", json={"name": "Second run suite"}).json()
    for suite_id in (first["id"], second["id"]):
        response = client.post(f"/api/v1/suites/{suite_id}/runs", json={"target_url": "https://example.com"})
        assert response.status_code == 201

    by_suite = client.get(f"/api/v1/runs?suite_id={first['id']}")
    by_status = client.get("/api/v1/runs?run_status=completed")
    combined = client.get(f"/api/v1/runs?suite_id={second['id']}&run_status=completed&limit=1")

    assert len(by_suite.json()) == 1
    assert by_suite.json()[0]["suite_id"] == first["id"]
    assert len(by_status.json()) == 2
    assert len(combined.json()) == 1
    assert combined.json()[0]["suite_id"] == second["id"]


def test_run_history_rejects_unknown_status_filter(client):
    assert client.get("/api/v1/runs?run_status=unknown").status_code == 422



def test_rerun_creates_a_new_execution_for_the_same_suite_and_target(client):
    suite = client.post("/api/v1/suites", json={"name": "Rerunnable suite"}).json()
    original = client.post(
        f"/api/v1/suites/{suite['id']}/runs",
        json={"target_url": "https://example.com"},
    ).json()

    response = client.post(f"/api/v1/runs/{original['id']}/rerun")

    assert response.status_code == 201
    rerun = response.json()
    assert rerun["id"] != original["id"]
    assert rerun["suite_id"] == original["suite_id"]
    assert rerun["target_url"] == original["target_url"]
    assert rerun["total"] == 0
    assert client.get("/api/v1/runs").json()[0]["id"] == rerun["id"]


def test_rerun_returns_not_found_for_unknown_run(client):
    assert client.post("/api/v1/runs/999/rerun").status_code == 404



def test_export_run_history_csv_includes_headers_and_runs(client):
    suite = client.post("/api/v1/suites", json={"name": "CSV export suite"}).json()
    client.post(
        f"/api/v1/suites/{suite['id']}/runs",
        json={"target_url": "https://example.com"},
    )

    response = client.get("/api/v1/runs/export/csv")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="testpilot-run-history.csv"' in response.headers["content-disposition"]
    assert "run_id,suite_id,target_url,status,total,passed,failed,started_at" in response.text
    assert "https://example.com" in response.text


def test_export_run_history_csv_returns_header_when_no_runs(client):
    response = client.get("/api/v1/runs/export/csv")
    assert response.status_code == 200
    assert len(response.text.splitlines()) == 1



def test_dashboard_summary_aggregates_all_workspace_records(client):
    first = client.post("/api/v1/suites", json={"name": "Analytics suite one"}).json()
    second = client.post("/api/v1/suites", json={"name": "Analytics suite two"}).json()
    client.post("/api/v1/cases", json={
        "suite_id": first["id"], "name": "Case one", "target_path": "/", "expected_status": 200,
    })
    client.post("/api/v1/cases", json={
        "suite_id": second["id"], "name": "Case two", "target_path": "/", "expected_status": 200,
    })
    from app.db.session import SessionLocal
    from app.models.entities import TestRun
    with SessionLocal() as db:
        db.add_all([
            TestRun(suite_id=first["id"], target_url="https://example.com", status="completed", total=1, passed=1, failed=0),
            TestRun(suite_id=second["id"], target_url="https://example.com", status="completed_with_failures", total=1, passed=0, failed=1),
        ])
        db.commit()

    response = client.get("/api/v1/analytics/summary")

    assert response.status_code == 200
    data = response.json()
    assert data["total_suites"] == 2
    assert data["total_cases"] == 2
    assert data["total_runs"] == 2
    assert data["passed_checks"] == 1
    assert data["failed_checks"] == 1
    assert data["pass_rate"] == 50


def test_dashboard_summary_handles_empty_workspace(client):
    response = client.get("/api/v1/analytics/summary")
    assert response.status_code == 200
    assert response.json() == {
        "total_suites": 0, "total_cases": 0, "total_runs": 0,
        "passed_checks": 0, "failed_checks": 0, "pass_rate": 0,
    }



def test_bulk_create_cases_imports_multiple_cases(client):
    suite = client.post("/api/v1/suites", json={"name": "Bulk import suite"}).json()
    response = client.post("/api/v1/cases/bulk", json={"cases": [
        {"suite_id": suite["id"], "name": "Home page", "target_path": "/", "expected_status": 200},
        {"suite_id": suite["id"], "name": "Login page", "target_path": "/login", "expected_status": 200},
    ]})
    assert response.status_code == 201
    assert len(response.json()) == 2
    assert len(client.get(f"/api/v1/cases?suite_id={suite['id']}").json()) == 2


def test_bulk_create_cases_is_atomic_when_suite_is_missing(client):
    suite = client.post("/api/v1/suites", json={"name": "Atomic import suite"}).json()
    response = client.post("/api/v1/cases/bulk", json={"cases": [
        {"suite_id": suite["id"], "name": "Valid case", "target_path": "/", "expected_status": 200},
        {"suite_id": 999, "name": "Invalid suite case", "target_path": "/missing", "expected_status": 404},
    ]})
    assert response.status_code == 404
    assert client.get(f"/api/v1/cases?suite_id={suite['id']}").json() == []


def test_bulk_create_cases_rejects_empty_or_oversized_payload(client):
    assert client.post("/api/v1/cases/bulk", json={"cases": []}).status_code == 422
    assert client.post("/api/v1/cases/bulk", json={"cases": [
        {"suite_id": 1, "name": f"Case {index}", "target_path": "/", "expected_status": 200}
        for index in range(101)
    ]}).status_code == 422



def test_bulk_delete_cases_removes_selected_records(client):
    suite = client.post("/api/v1/suites", json={"name": "Bulk delete suite"}).json()
    ids = []
    for name in ("Delete one", "Keep this", "Delete two"):
        case = client.post("/api/v1/cases", json={
            "suite_id": suite["id"], "name": name, "target_path": "/", "expected_status": 200,
        }).json()
        ids.append(case["id"])

    response = client.post("/api/v1/cases/bulk-delete", json={"ids": [ids[0], ids[2]]})

    assert response.status_code == 200
    assert response.json()["deleted_count"] == 2
    remaining = client.get(f"/api/v1/cases?suite_id={suite['id']}").json()
    assert [case["name"] for case in remaining] == ["Keep this"]


def test_bulk_delete_cases_is_atomic_for_missing_ids(client):
    suite = client.post("/api/v1/suites", json={"name": "Atomic delete suite"}).json()
    case = client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Keep me", "target_path": "/", "expected_status": 200,
    }).json()
    response = client.post("/api/v1/cases/bulk-delete", json={"ids": [case["id"], 999]})
    assert response.status_code == 404
    assert len(client.get(f"/api/v1/cases?suite_id={suite['id']}").json()) == 1


def test_bulk_delete_cases_rejects_empty_duplicate_and_oversized_ids(client):
    assert client.post("/api/v1/cases/bulk-delete", json={"ids": []}).status_code == 422
    assert client.post("/api/v1/cases/bulk-delete", json={"ids": [1, 1]}).status_code == 422
    assert client.post("/api/v1/cases/bulk-delete", json={"ids": list(range(1, 102))}).status_code == 422


def test_delete_run_removes_run_and_saved_results(client):
    suite = client.post("/api/v1/suites", json={"name": "Run deletion suite"}).json()
    run = client.post(
        f"/api/v1/suites/{suite['id']}/runs",
        json={"target_url": "https://example.com"},
    ).json()
    response = client.delete(f"/api/v1/runs/{run['id']}")
    assert response.status_code == 204
    assert client.get(f"/api/v1/runs/{run['id']}").status_code == 404
    assert client.get("/api/v1/runs").json() == []


def test_delete_run_returns_not_found_for_unknown_id(client):
    assert client.delete("/api/v1/runs/999").status_code == 404


def test_run_history_can_filter_by_target_url(client):
    suite = client.post("/api/v1/suites", json={"name": "Target filter suite"}).json()
    for target in ("https://staging.example.com", "https://preview.example.org"):
        response = client.post(
            f"/api/v1/suites/{suite['id']}/runs", json={"target_url": target}
        )
        assert response.status_code == 201
    response = client.get("/api/v1/runs?target_contains=staging")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["target_url"] == "https://staging.example.com"


def test_run_target_filter_rejects_empty_query(client):
    assert client.get("/api/v1/runs?target_contains=").status_code == 422


def test_duplicate_case_copies_definition_into_same_suite(client):
    suite = client.post("/api/v1/suites", json={"name": "Case clone suite"}).json()
    original = client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Checkout request",
        "description": "Validate checkout response", "target_path": "/checkout",
        "expected_status": 201,
    }).json()
    response = client.post(f"/api/v1/cases/{original['id']}/duplicate")
    assert response.status_code == 201
    duplicate = response.json()
    assert duplicate["id"] != original["id"]
    assert duplicate["suite_id"] == original["suite_id"]
    assert duplicate["name"] == "Checkout request (copy)"
    assert duplicate["description"] == original["description"]
    assert duplicate["target_path"] == original["target_path"]
    assert duplicate["expected_status"] == original["expected_status"]


def test_duplicate_case_returns_not_found_for_unknown_case(client):
    assert client.post("/api/v1/cases/999/duplicate").status_code == 404


def test_export_cases_csv_includes_header_and_case_fields(client):
    suite = client.post("/api/v1/suites", json={"name": "Case export suite"}).json()
    client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Landing page", "description": "Public entry",
        "target_path": "/", "expected_status": 200,
    })
    response = client.get(f"/api/v1/cases/export/csv?suite_id={suite['id']}")
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "case_id,suite_id,name,description,target_path,expected_status,created_at" in response.text
    assert "Landing page" in response.text
    assert "Public entry" in response.text


def test_export_cases_csv_can_export_all_suites(client):
    suite = client.post("/api/v1/suites", json={"name": "All cases export"}).json()
    client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Global export case",
        "target_path": "/", "expected_status": 200,
    })
    response = client.get("/api/v1/cases/export/csv")
    assert response.status_code == 200
    assert "Global export case" in response.text


def test_suite_analytics_reports_counts_and_pass_rate(client, monkeypatch):
    from app.api.routes import runs as runs_route
    from app.models.entities import TestRun
    from app.db.session import SessionLocal

    suite = client.post("/api/v1/suites", json={"name": "Analytics suite"}).json()
    client.post("/api/v1/cases", json={
        "suite_id": suite["id"], "name": "Case one", "target_path": "/", "expected_status": 200,
    })
    with SessionLocal() as db:
        db.add(TestRun(suite_id=suite["id"], target_url="https://example.com",
                       status="completed_with_failures", total=2, passed=1, failed=1))
        db.commit()

    response = client.get("/api/v1/analytics/suites")
    assert response.status_code == 200
    row = next(item for item in response.json() if item["suite_id"] == suite["id"])
    assert row["total_cases"] == 1
    assert row["total_runs"] == 1
    assert row["passed_checks"] == 1
    assert row["failed_checks"] == 1
    assert row["pass_rate"] == 50.0


def test_suite_analytics_returns_empty_list_without_suites(client):
    assert client.get("/api/v1/analytics/suites").json() == []


def test_compare_runs_reports_case_status_and_duration_changes(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult

    suite = client.post("/api/v1/suites", json={"name": "Comparison suite"}).json()
    with SessionLocal() as db:
        first = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed", total=1, passed=1, failed=0)
        second = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed_with_failures", total=1, passed=0, failed=1)
        db.add_all([first, second])
        db.flush()
        db.add_all([
            TestResult(run_id=first.id, case_id=77, case_name="Homepage", status="passed", expected_status=200, actual_status=200, duration_ms=120, error_message=""),
            TestResult(run_id=second.id, case_id=77, case_name="Homepage", status="failed", expected_status=200, actual_status=500, duration_ms=240, error_message="Unexpected status"),
        ])
        db.commit()
        first_id, second_id = first.id, second.id

    response = client.get(f"/api/v1/runs/compare?first_run_id={first_id}&second_run_id={second_id}")
    assert response.status_code == 200
    item = response.json()["cases"][0]
    assert item["case_name"] == "Homepage"
    assert item["first_status"] == "passed"
    assert item["second_status"] == "failed"
    assert item["first_duration_ms"] == 120
    assert item["second_duration_ms"] == 240
    assert item["status_changed"] is True


def test_compare_runs_rejects_same_or_missing_run_ids(client):
    assert client.get("/api/v1/runs/compare?first_run_id=1&second_run_id=1").status_code == 422
    assert client.get("/api/v1/runs/compare?first_run_id=1&second_run_id=2").status_code == 404


def test_execution_trend_returns_daily_buckets_for_requested_window(client):
    from datetime import datetime, timedelta, timezone
    from app.db.session import SessionLocal
    from app.models.entities import TestRun

    suite = client.post("/api/v1/suites", json={"name": "Trend suite"}).json()
    today = datetime.now(timezone.utc).date()
    with SessionLocal() as db:
        db.add(TestRun(
            suite_id=suite["id"], target_url="https://example.com", status="completed",
            total=3, passed=2, failed=1,
            started_at=datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc),
        ))
        db.commit()

    response = client.get("/api/v1/analytics/trend?days=3")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 3
    assert rows[-1]["date"] == today.isoformat()
    assert rows[-1]["runs"] == 1
    assert rows[-1]["passed_checks"] == 2
    assert rows[-1]["failed_checks"] == 1
    assert rows[-1]["pass_rate"] == 66.67


def test_execution_trend_validates_requested_window(client):
    assert client.get("/api/v1/analytics/trend?days=0").status_code == 422
    assert client.get("/api/v1/analytics/trend?days=91").status_code == 422


def test_rerun_failed_executes_only_cases_that_failed_previously(client, monkeypatch):
    from app.api.routes import runs as runs_route
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult

    suite = client.post("/api/v1/suites", json={"name": "Retry failed suite"}).json()
    case_ids = []
    for name in ("Previously passed", "Previously failed"):
        case_ids.append(client.post("/api/v1/cases", json={
            "suite_id": suite["id"], "name": name, "target_path": "/", "expected_status": 200,
        }).json()["id"])
    with SessionLocal() as db:
        previous = TestRun(suite_id=suite["id"], target_url="https://example.com",
                           status="completed_with_failures", total=2, passed=1, failed=1)
        db.add(previous)
        db.flush()
        db.add_all([
            TestResult(run_id=previous.id, case_id=case_ids[0], case_name="Previously passed",
                       status="passed", expected_status=200, actual_status=200, duration_ms=10, error_message=""),
            TestResult(run_id=previous.id, case_id=case_ids[1], case_name="Previously failed",
                       status="failed", expected_status=200, actual_status=500, duration_ms=10, error_message="failed"),
        ])
        db.commit()
        previous_id = previous.id

    executed = []
    def fake_execute(case, target):
        executed.append(case.id)
        return {"case_id": case.id, "case_name": case.name, "status": "passed",
                "actual_status": 200, "expected_status": case.expected_status,
                "duration_ms": 15, "error_message": ""}
    monkeypatch.setattr(runs_route, "execute_case", fake_execute)
    response = client.post(f"/api/v1/runs/{previous_id}/rerun-failed")
    assert response.status_code == 201
    assert executed == [case_ids[1]]
    assert response.json()["total"] == 1
    assert response.json()["passed"] == 1


def test_rerun_failed_rejects_runs_without_failed_results(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun

    suite = client.post("/api/v1/suites", json={"name": "No retry suite"}).json()
    with SessionLocal() as db:
        run = TestRun(suite_id=suite["id"], target_url="https://example.com",
                      status="completed", total=0, passed=0, failed=0)
        db.add(run)
        db.commit()
        run_id = run.id
    assert client.post(f"/api/v1/runs/{run_id}/rerun-failed").status_code == 409


def test_import_cases_csv_creates_cases_for_selected_suite(client):
    suite = client.post("/api/v1/suites", json={"name": "CSV import suite"}).json()
    content = "name,description,target_path,expected_status\nHomepage,Landing page,/,200\nLogin,Authentication,/login,200\n"
    response = client.post(f"/api/v1/cases/import-csv?suite_id={suite['id']}", content=content,
                           headers={"Content-Type": "text/csv"})
    assert response.status_code == 201
    assert len(response.json()) == 2
    assert {item["name"] for item in response.json()} == {"Homepage", "Login"}


def test_import_cases_csv_rejects_invalid_rows_atomically(client):
    suite = client.post("/api/v1/suites", json={"name": "CSV atomic suite"}).json()
    content = "name,target_path,expected_status\nValid,/valid,200\nInvalid,not-a-path,200\n"
    response = client.post(f"/api/v1/cases/import-csv?suite_id={suite['id']}", content=content,
                           headers={"Content-Type": "text/csv"})
    assert response.status_code == 422
    assert client.get(f"/api/v1/cases?suite_id={suite['id']}").json() == []


def test_import_cases_csv_requires_expected_columns(client):
    response = client.post("/api/v1/cases/import-csv", content="name,path\nHome,/\n",
                           headers={"Content-Type": "text/csv"})
    assert response.status_code == 422


def test_suite_list_search_matches_name_and_description(client):
    client.post("/api/v1/suites", json={"name": "Checkout flow", "description": "Payment journey"})
    client.post("/api/v1/suites", json={"name": "Account smoke", "description": "Profile checks"})
    by_name = client.get("/api/v1/suites?search=checkout")
    by_description = client.get("/api/v1/suites?search=payment")
    assert [item["name"] for item in by_name.json()] == ["Checkout flow"]
    assert [item["name"] for item in by_description.json()] == ["Checkout flow"]
    assert client.get("/api/v1/suites?search=missing").json() == []


def test_suite_search_rejects_empty_term(client):
    assert client.get("/api/v1/suites?search=").status_code == 422


def test_case_execution_history_lists_saved_results_newest_first(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "Case history suite"}).json()
    case = client.post("/api/v1/cases", json={"suite_id": suite["id"], "name": "Homepage", "target_path": "/", "expected_status": 200}).json()
    with SessionLocal() as db:
        first = TestRun(suite_id=suite["id"], target_url="https://one.example", status="completed", total=1, passed=1, failed=0)
        second = TestRun(suite_id=suite["id"], target_url="https://two.example", status="completed_with_failures", total=1, passed=0, failed=1)
        db.add_all([first, second]); db.flush()
        db.add_all([
            TestResult(run_id=first.id, case_id=case["id"], case_name="Homepage", status="passed", expected_status=200, actual_status=200, duration_ms=80, error_message=""),
            TestResult(run_id=second.id, case_id=case["id"], case_name="Homepage", status="failed", expected_status=200, actual_status=500, duration_ms=120, error_message="Unexpected status"),
        ]); db.commit()
    response = client.get(f"/api/v1/cases/{case['id']}/history")
    assert response.status_code == 200
    assert [row["status"] for row in response.json()] == ["failed", "passed"]
    assert response.json()[0]["target_url"] == "https://two.example"


def test_case_history_returns_not_found_for_unknown_case(client):
    assert client.get("/api/v1/cases/999/history").status_code == 404


def test_suite_json_export_contains_suite_definition_and_cases(client):
    suite = client.post("/api/v1/suites", json={"name": "Backup suite", "description": "Exportable"}).json()
    client.post("/api/v1/cases", json={"suite_id": suite["id"], "name": "Homepage", "description": "Smoke", "target_path": "/", "expected_status": 200})
    response = client.get(f"/api/v1/suites/{suite['id']}/export/json")
    assert response.status_code == 200
    data = response.json()
    assert data["format"] == "testpilot-suite-v1"
    assert data["suite"]["name"] == "Backup suite"
    assert data["cases"][0]["name"] == "Homepage"


def test_suite_json_import_restores_suite_and_cases(client):
    payload = {"format": "testpilot-suite-v1", "suite": {"name": "Restored suite", "description": "From backup"},
               "cases": [{"name": "Login", "description": "Login smoke", "target_path": "/login", "expected_status": 200}]}
    response = client.post("/api/v1/suites/import/json", json=payload)
    assert response.status_code == 201
    suite = response.json()
    cases = client.get(f"/api/v1/cases?suite_id={suite['id']}").json()
    assert suite["name"] == "Restored suite"
    assert len(cases) == 1 and cases[0]["name"] == "Login"


def test_suite_json_import_rejects_invalid_backup_without_partial_suite(client):
    response = client.post("/api/v1/suites/import/json", json={
        "format": "testpilot-suite-v1", "suite": {"name": "Bad backup"},
        "cases": [{"name": "Invalid", "target_path": "not-a-path", "expected_status": 200}],
    })
    assert response.status_code == 422
    assert client.get("/api/v1/suites").json() == []


def test_execute_selected_cases_runs_only_requested_cases(client, monkeypatch):
    from app.api.routes import runs as runs_route
    suite = client.post("/api/v1/suites", json={"name": "Selected run suite"}).json()
    ids = []
    for name in ("One", "Two", "Three"):
        ids.append(client.post("/api/v1/cases", json={"suite_id": suite["id"], "name": name, "target_path": "/", "expected_status": 200}).json()["id"])
    executed = []
    def fake_execute(case, target):
        executed.append(case.id)
        return {"case_id": case.id, "case_name": case.name, "status": "passed", "actual_status": 200,
                "expected_status": case.expected_status, "duration_ms": 10, "error_message": ""}
    monkeypatch.setattr(runs_route, "execute_case", fake_execute)
    response = client.post(f"/api/v1/suites/{suite['id']}/runs/selected", json={
        "case_ids": [ids[0], ids[2]], "target_url": "https://example.com",
    })
    assert response.status_code == 201
    assert executed == [ids[0], ids[2]]
    assert response.json()["total"] == 2 and response.json()["passed"] == 2


def test_execute_selected_cases_rejects_case_from_another_suite(client):
    first = client.post("/api/v1/suites", json={"name": "First selected suite"}).json()
    second = client.post("/api/v1/suites", json={"name": "Second selected suite"}).json()
    case = client.post("/api/v1/cases", json={"suite_id": second["id"], "name": "Foreign case", "target_path": "/", "expected_status": 200}).json()
    response = client.post(f"/api/v1/suites/{first['id']}/runs/selected", json={
        "case_ids": [case["id"]], "target_url": "https://example.com",
    })
    assert response.status_code == 404


def test_selected_run_rejects_duplicate_case_ids(client):
    suite = client.post("/api/v1/suites", json={"name": "Duplicate selected suite"}).json()
    response = client.post(f"/api/v1/suites/{suite['id']}/runs/selected", json={
        "case_ids": [1, 1], "target_url": "https://example.com",
    })
    assert response.status_code == 422


def test_search_run_results_filters_by_status_and_case_name(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "Result search suite"}).json()
    with SessionLocal() as db:
        run = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed_with_failures", total=2, passed=1, failed=1)
        db.add(run); db.flush()
        db.add_all([
            TestResult(run_id=run.id, case_id=101, case_name="Login form", status="failed", expected_status=200, actual_status=500, duration_ms=90, error_message="Server error"),
            TestResult(run_id=run.id, case_id=102, case_name="Homepage", status="passed", expected_status=200, actual_status=200, duration_ms=30, error_message=""),
        ]); db.commit()
    failed = client.get("/api/v1/runs/results/search?status=failed&case_contains=login")
    assert failed.status_code == 200 and len(failed.json()) == 1
    assert failed.json()[0]["case_name"] == "Login form"
    assert client.get("/api/v1/runs/results/search?case_contains=missing").json() == []


def test_search_run_results_validates_status_filter(client):
    assert client.get("/api/v1/runs/results/search?status=skipped").status_code == 422


def test_failure_hotspots_ranks_cases_by_failure_count(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "Hotspot suite"}).json()
    with SessionLocal() as db:
        run = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed_with_failures", total=3, passed=1, failed=2)
        db.add(run); db.flush()
        db.add_all([
            TestResult(run_id=run.id, case_id=201, case_name="Login", status="failed", expected_status=200, actual_status=500, duration_ms=10, error_message="500"),
            TestResult(run_id=run.id, case_id=202, case_name="Search", status="failed", expected_status=200, actual_status=404, duration_ms=10, error_message="404"),
            TestResult(run_id=run.id, case_id=203, case_name="Home", status="passed", expected_status=200, actual_status=200, duration_ms=10, error_message=""),
        ]); db.commit()
    response = client.get("/api/v1/analytics/failure-hotspots")
    assert response.status_code == 200
    assert {row["case_name"] for row in response.json()} == {"Login", "Search"}
    assert response.json()[0]["failure_count"] == 1


def test_failure_hotspots_respects_limit(client):
    assert client.get("/api/v1/analytics/failure-hotspots?limit=0").status_code == 422


def test_flaky_cases_detects_mixed_pass_and_failure_history(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "Flaky suite"}).json()
    with SessionLocal() as db:
        run_one = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed", total=1, passed=1, failed=0)
        run_two = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed_with_failures", total=1, passed=0, failed=1)
        db.add_all([run_one, run_two]); db.flush()
        db.add_all([
            TestResult(run_id=run_one.id, case_id=301, case_name="Intermittent login", status="passed", expected_status=200, actual_status=200, duration_ms=50, error_message=""),
            TestResult(run_id=run_two.id, case_id=301, case_name="Intermittent login", status="failed", expected_status=200, actual_status=500, duration_ms=50, error_message="500"),
        ]); db.commit()
    response = client.get("/api/v1/analytics/flaky-cases")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["flaky_rate"] == 50.0


def test_flaky_cases_omits_cases_with_consistent_outcomes(client):
    assert client.get("/api/v1/analytics/flaky-cases?limit=0").status_code == 422


def test_slowest_cases_ranks_by_average_duration_and_minimum_samples(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "Slow case suite"}).json()
    with SessionLocal() as db:
        run = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed", total=3, passed=3, failed=0)
        db.add(run); db.flush()
        db.add_all([
            TestResult(run_id=run.id, case_id=401, case_name="Slow endpoint", status="passed", expected_status=200, actual_status=200, duration_ms=500, error_message=""),
            TestResult(run_id=run.id, case_id=401, case_name="Slow endpoint", status="passed", expected_status=200, actual_status=200, duration_ms=700, error_message=""),
            TestResult(run_id=run.id, case_id=402, case_name="Fast endpoint", status="passed", expected_status=200, actual_status=200, duration_ms=30, error_message=""),
        ]); db.commit()
    response = client.get("/api/v1/analytics/slowest-cases?minimum_runs=2")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["case_name"] == "Slow endpoint"
    assert response.json()[0]["average_duration_ms"] == 600


def test_slowest_cases_validates_limits(client):
    assert client.get("/api/v1/analytics/slowest-cases?minimum_runs=0").status_code == 422


def test_export_run_json_includes_run_metadata_and_results(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "JSON report suite"}).json()
    with SessionLocal() as db:
        run = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed_with_failures", total=1, passed=0, failed=1)
        db.add(run); db.flush()
        db.add(TestResult(run_id=run.id, case_id=501, case_name="Checkout", status="failed", expected_status=200, actual_status=500, duration_ms=123, error_message="Unexpected status"))
        db.commit(); run_id = run.id
    response = client.get(f"/api/v1/runs/{run_id}/export/json")
    assert response.status_code == 200
    data = response.json()
    assert data["format"] == "testpilot-run-v1"
    assert data["run"]["failed"] == 1
    assert data["results"][0]["case_name"] == "Checkout"
    assert data["results"][0]["duration_ms"] == 123


def test_export_run_json_returns_not_found_for_missing_run(client):
    assert client.get("/api/v1/runs/999/export/json").status_code == 404


def test_bulk_delete_runs_removes_runs_and_cascaded_results(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "Bulk run delete suite"}).json()
    with SessionLocal() as db:
        first = TestRun(suite_id=suite["id"], target_url="https://one.example", status="completed", total=1, passed=1, failed=0)
        second = TestRun(suite_id=suite["id"], target_url="https://two.example", status="completed", total=1, passed=1, failed=0)
        db.add_all([first, second]); db.flush()
        db.add_all([
            TestResult(run_id=first.id, case_id=601, case_name="One", status="passed", expected_status=200, actual_status=200, duration_ms=10, error_message=""),
            TestResult(run_id=second.id, case_id=602, case_name="Two", status="passed", expected_status=200, actual_status=200, duration_ms=10, error_message=""),
        ]); db.commit(); ids = [first.id, second.id]
    response = client.post("/api/v1/runs/bulk-delete", json={"ids": ids})
    assert response.status_code == 200
    assert response.json()["deleted_count"] == 2
    assert client.get(f"/api/v1/runs/{ids[0]}").status_code == 404
    with SessionLocal() as db:
        assert db.query(TestResult).count() == 0


def test_bulk_delete_runs_is_atomic_when_any_id_is_missing(client):
    suite = client.post("/api/v1/suites", json={"name": "Atomic run delete suite"}).json()
    run = client.post(f"/api/v1/suites/{suite['id']}/runs", json={"target_url": "https://example.com"}).json()
    response = client.post("/api/v1/runs/bulk-delete", json={"ids": [run["id"], 999]})
    assert response.status_code == 404
    assert client.get(f"/api/v1/runs/{run['id']}").status_code == 200


def test_bulk_delete_runs_rejects_duplicate_or_empty_ids(client):
    assert client.post("/api/v1/runs/bulk-delete", json={"ids": []}).status_code == 422
    assert client.post("/api/v1/runs/bulk-delete", json={"ids": [1, 1]}).status_code == 422


def test_run_history_filters_by_inclusive_date_range(client):
    from datetime import datetime, timezone
    from app.db.session import SessionLocal
    from app.models.entities import TestRun
    suite = client.post("/api/v1/suites", json={"name": "Date filter suite"}).json()
    with SessionLocal() as db:
        db.add_all([
            TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed", total=0, passed=0, failed=0, started_at=datetime(2026, 1, 1, tzinfo=timezone.utc)),
            TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed", total=0, passed=0, failed=0, started_at=datetime(2026, 1, 3, tzinfo=timezone.utc)),
            TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed", total=0, passed=0, failed=0, started_at=datetime(2026, 1, 5, tzinfo=timezone.utc)),
        ]); db.commit()
    response = client.get("/api/v1/runs?started_after=2026-01-02T00:00:00Z&started_before=2026-01-04T00:00:00Z")
    assert response.status_code == 200 and len(response.json()) == 1
    assert response.json()[0]["started_at"].startswith("2026-01-03")


def test_run_history_rejects_reversed_date_range(client):
    assert client.get("/api/v1/runs?started_after=2026-02-01T00:00:00Z&started_before=2026-01-01T00:00:00Z").status_code == 422


def test_filtered_result_csv_export_applies_status_and_case_filters(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "Filtered CSV suite"}).json()
    with SessionLocal() as db:
        run = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed_with_failures", total=2, passed=1, failed=1)
        db.add(run); db.flush()
        db.add_all([
            TestResult(run_id=run.id, case_id=801, case_name="Checkout", status="failed", expected_status=200, actual_status=500, duration_ms=10, error_message="Server error"),
            TestResult(run_id=run.id, case_id=802, case_name="Homepage", status="passed", expected_status=200, actual_status=200, duration_ms=5, error_message=""),
        ]); db.commit()
    response = client.get("/api/v1/runs/results/export/csv?status=failed&case_contains=check")
    assert response.status_code == 200 and "Checkout" in response.text and "Homepage" not in response.text


def test_filtered_result_csv_export_rejects_unknown_status(client):
    assert client.get("/api/v1/runs/results/export/csv?status=skipped").status_code == 422


def test_case_history_csv_export_supports_failed_filter(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "Case CSV suite"}).json()
    case = client.post("/api/v1/cases", json={"suite_id": suite["id"], "name": "Login history", "target_path": "/login", "expected_status": 200}).json()
    with SessionLocal() as db:
        run = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed_with_failures", total=1, passed=0, failed=1)
        db.add(run); db.flush()
        db.add(TestResult(run_id=run.id, case_id=case["id"], case_name=case["name"], status="failed", expected_status=200, actual_status=500, duration_ms=10, error_message="failed"))
        db.commit()
    response = client.get(f"/api/v1/cases/{case['id']}/history/export/csv?status=failed")
    assert response.status_code == 200 and "Login history" in response.text and "failed" in response.text


def test_case_history_csv_export_returns_not_found_for_unknown_case(client):
    assert client.get("/api/v1/cases/999/history/export/csv").status_code == 404


def test_suite_readiness_reports_empty_suite_as_not_ready(client):
    suite = client.post("/api/v1/suites", json={"name": "Empty readiness suite"}).json()
    response = client.get(f"/api/v1/suites/{suite['id']}/readiness")
    assert response.status_code == 200 and response.json()["ready"] is False
    assert response.json()["checks"][0]["key"] == "has_cases"


def test_suite_readiness_detects_duplicate_paths_and_missing_descriptions(client):
    suite = client.post("/api/v1/suites", json={"name": "Readiness checks"}).json()
    for name in ("First path", "Second path"):
        client.post("/api/v1/cases", json={"suite_id": suite["id"], "name": name, "target_path": "/login", "expected_status": 200})
    response = client.get(f"/api/v1/suites/{suite['id']}/readiness")
    checks = {item["key"]: item for item in response.json()["checks"]}
    assert checks["unique_paths"]["passed"] is False and checks["descriptions"]["passed"] is False


def test_suite_readiness_returns_not_found_for_unknown_suite(client):
    assert client.get("/api/v1/suites/999/readiness").status_code == 404


def test_status_code_distribution_groups_actual_responses_and_failure_counts(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "Status distribution suite"}).json()
    with SessionLocal() as db:
        run = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed_with_failures", total=3, passed=1, failed=2)
        db.add(run); db.flush()
        db.add_all([
            TestResult(run_id=run.id, case_id=901, case_name="A", status="passed", expected_status=200, actual_status=200, duration_ms=10, error_message=""),
            TestResult(run_id=run.id, case_id=902, case_name="B", status="failed", expected_status=200, actual_status=500, duration_ms=10, error_message="500"),
            TestResult(run_id=run.id, case_id=903, case_name="C", status="failed", expected_status=200, actual_status=500, duration_ms=10, error_message="500"),
        ]); db.commit()
    response = client.get("/api/v1/analytics/status-codes")
    by_code = {item["label"]: item for item in response.json()}
    assert response.status_code == 200 and by_code["500"]["result_count"] == 2
    assert by_code["500"]["failed_count"] == 2 and by_code["500"]["share_percent"] == 66.67


def test_status_code_distribution_validates_limit(client):
    assert client.get("/api/v1/analytics/status-codes?limit=0").status_code == 422


def test_target_host_analytics_groups_ports_and_schemes_by_hostname(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun
    suite = client.post("/api/v1/suites", json={"name": "Target host suite"}).json()
    with SessionLocal() as db:
        db.add_all([
            TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed", total=2, passed=2, failed=0),
            TestRun(suite_id=suite["id"], target_url="http://example.com:8080", status="completed_with_failures", total=2, passed=1, failed=1),
            TestRun(suite_id=suite["id"], target_url="https://other.example", status="completed", total=1, passed=1, failed=0),
        ]); db.commit()
    response = client.get("/api/v1/analytics/target-hosts")
    example = next(item for item in response.json() if item["host"] == "example.com")
    assert response.status_code == 200 and example["runs"] == 2 and example["failed_runs"] == 1
    assert example["pass_rate"] == 75.0 and example["failed_run_rate"] == 50.0


def test_target_host_analytics_validates_limit(client):
    assert client.get("/api/v1/analytics/target-hosts?limit=0").status_code == 422


def test_failure_category_analytics_classifies_timeout_server_and_client_errors(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "Failure categories suite"}).json()
    with SessionLocal() as db:
        run = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed_with_failures", total=3, passed=0, failed=3)
        db.add(run); db.flush()
        db.add_all([
            TestResult(run_id=run.id, case_id=1001, case_name="Timeout", status="failed", expected_status=200, actual_status=None, duration_ms=1000, error_message="Navigation timeout"),
            TestResult(run_id=run.id, case_id=1002, case_name="Server", status="failed", expected_status=200, actual_status=503, duration_ms=20, error_message="HTTP 503"),
            TestResult(run_id=run.id, case_id=1003, case_name="Client", status="failed", expected_status=200, actual_status=404, duration_ms=20, error_message="HTTP 404"),
        ]); db.commit()
    response = client.get("/api/v1/analytics/failure-categories")
    by_category = {item["category"]: item for item in response.json()}
    assert response.status_code == 200 and by_category["timeout"]["failure_count"] == 1
    assert by_category["server_error"]["failure_count"] == 1 and by_category["client_error"]["failure_count"] == 1


def test_failure_category_analytics_validates_limit(client):
    assert client.get("/api/v1/analytics/failure-categories?limit=0").status_code == 422


def test_suite_playwright_export_generates_spec_with_path_and_expected_status(client):
    suite = client.post("/api/v1/suites", json={"name": 'Checkout "smoke"', "description": "Generated spec"}).json()
    client.post("/api/v1/cases", json={"suite_id": suite["id"], "name": "Payment page", "target_path": "/checkout?mode=card", "expected_status": 201})
    response = client.get(f"/api/v1/suites/{suite['id']}/export/playwright")
    assert response.status_code == 200
    assert "import { test, expect } from '@playwright/test';" in response.text
    assert 'new URL("/checkout?mode=card", baseUrl)' in response.text
    assert "expect(response?.status()).toBe(201)" in response.text and "TESTPILOT_BASE_URL" in response.text


def test_suite_playwright_export_returns_not_found_for_unknown_suite(client):
    assert client.get("/api/v1/suites/999/export/playwright").status_code == 404


def test_suite_stability_uses_latest_completed_runs_and_excludes_running(client):
    from datetime import datetime, timedelta, timezone
    from app.db.session import SessionLocal
    from app.models.entities import TestRun
    suite = client.post("/api/v1/suites", json={"name": "Stability suite"}).json()
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        db.add_all([
            TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed", total=1, passed=1, failed=0, started_at=now - timedelta(minutes=3)),
            TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed_with_failures", total=1, passed=0, failed=1, started_at=now - timedelta(minutes=2)),
            TestRun(suite_id=suite["id"], target_url="https://example.com", status="running", total=1, passed=0, failed=0, started_at=now - timedelta(minutes=1)),
        ]); db.commit()
    response = client.get("/api/v1/analytics/suite-stability?runs_per_suite=2")
    metric = next(item for item in response.json() if item["suite_id"] == suite["id"])
    assert response.status_code == 200 and metric["runs_observed"] == 2
    assert metric["stable_runs"] == 1 and metric["stability_rate"] == 50.0


def test_suite_stability_validates_window(client):
    assert client.get("/api/v1/analytics/suite-stability?runs_per_suite=0").status_code == 422


def test_coverage_gaps_returns_only_cases_without_saved_results(client):
    from app.db.session import SessionLocal
    from app.models.entities import TestRun, TestResult
    suite = client.post("/api/v1/suites", json={"name": "Coverage suite"}).json()
    covered = client.post("/api/v1/cases", json={"suite_id": suite["id"], "name": "Covered", "target_path": "/", "expected_status": 200}).json()
    uncovered = client.post("/api/v1/cases", json={"suite_id": suite["id"], "name": "Not covered", "target_path": "/health", "expected_status": 200}).json()
    with SessionLocal() as db:
        run = TestRun(suite_id=suite["id"], target_url="https://example.com", status="completed", total=1, passed=1, failed=0)
        db.add(run); db.flush()
        db.add(TestResult(run_id=run.id, case_id=covered["id"], case_name="Covered", status="passed", expected_status=200, actual_status=200, duration_ms=10, error_message=""))
        db.commit()
    response = client.get(f"/api/v1/analytics/coverage-gaps?suite_id={suite['id']}")
    assert response.status_code == 200 and [item["case_id"] for item in response.json()] == [uncovered["id"]]
    assert response.json()[0]["suite_name"] == "Coverage suite"


def test_coverage_gaps_validates_suite_filter_and_limit(client):
    assert client.get("/api/v1/analytics/coverage-gaps?suite_id=0").status_code == 422
    assert client.get("/api/v1/analytics/coverage-gaps?limit=0").status_code == 422


def test_export_run_as_junit_xml_includes_pass_and_failure_cases(client):
    from xml.etree import ElementTree

    from app.db.session import SessionLocal
    from app.models.entities import TestSuite, TestRun, TestResult

    db = SessionLocal()
    suite = TestSuite(name="JUnit export suite")
    db.add(suite)
    db.flush()
    run = TestRun(
        suite_id=suite.id, target_url="https://example.com",
        status="completed_with_failures", total=2, passed=1, failed=1,
    )
    db.add(run)
    db.flush()
    db.add_all([
        TestResult(
            run_id=run.id, case_id=1, case_name="Homepage",
            status="passed", expected_status=200, actual_status=200, duration_ms=120,
        ),
        TestResult(
            run_id=run.id, case_id=2, case_name="Checkout",
            status="failed", expected_status=200, actual_status=500,
            duration_ms=350, error_message="Unexpected server error",
        ),
    ])
    run_id = run.id
    db.commit()
    db.close()

    response = client.get(f"/api/v1/runs/{run_id}/export/junit")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/xml")
    assert f'testpilot-run-{run_id}.xml' in response.headers["content-disposition"]
    report = ElementTree.fromstring(response.content)
    test_suite = report.find("testsuite")
    assert test_suite is not None
    assert test_suite.attrib["tests"] == "2"
    assert test_suite.attrib["failures"] == "1"
    assert test_suite.find("testcase[@name='Homepage']") is not None
    failure_case = test_suite.find("testcase[@name='Checkout']")
    assert failure_case is not None
    assert failure_case.find("failure").attrib["message"] == "Unexpected server error"


def test_export_junit_xml_returns_404_for_unknown_run(client):
    response = client.get("/api/v1/runs/999999/export/junit")
    assert response.status_code == 404
