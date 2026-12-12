from app.main import app


def test_release_quality_gate_endpoint_is_in_openapi_contract():
    schema = app.openapi()
    operation = schema["paths"]["/api/v1/quality-gates/suites"]["get"]

    assert operation["operationId"] == "evaluate_suite_quality_gates_api_v1_quality_gates_suites_get"
    assert {parameter["name"] for parameter in operation["parameters"]} == {
        "min_runs",
        "max_failure_rate",
        "recent_runs",
    }


def test_analytics_quality_endpoints_are_registered():
    paths = app.openapi()["paths"]

    assert "/api/v1/analytics/duration-budgets" in paths
    assert "/api/v1/analytics/case-risk" in paths


def test_health_and_core_resource_routes_remain_registered():
    paths = app.openapi()["paths"]

    assert "/health" in paths
    assert "/api/v1/suites" in paths
    assert "/api/v1/cases" in paths
    assert "/api/v1/runs" in paths
