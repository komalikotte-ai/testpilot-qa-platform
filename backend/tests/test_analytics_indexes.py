from sqlalchemy import inspect

from app.db.session import engine


def test_run_analytics_indexes_are_created():
    indexes = {item["name"] for item in inspect(engine).get_indexes("test_runs")}

    assert "ix_test_runs_suite_started" in indexes
    assert "ix_test_runs_status_started" in indexes


def test_result_analytics_indexes_are_created():
    indexes = {item["name"] for item in inspect(engine).get_indexes("test_results")}

    assert "ix_test_results_case_run" in indexes
    assert "ix_test_results_run_status" in indexes
