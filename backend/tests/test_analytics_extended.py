from app.db.session import SessionLocal
from app.models.entities import TestSuite, TestCase, TestRun, TestResult



def test_regression_endpoint_detects_pass_to_fail(client):
    db=SessionLocal(); s=TestSuite(name="Regression"); db.add(s); db.flush()
    c=TestCase(suite_id=s.id,name="Home",target_path="/"); db.add(c); db.flush()
    old=TestRun(suite_id=s.id,target_url="https://example.com",status="completed",total=1,passed=1,failed=0)
    new=TestRun(suite_id=s.id,target_url="https://example.com",status="completed_with_failures",total=1,passed=0,failed=1); db.add_all([old,new]); db.flush()
    db.add_all([TestResult(run_id=old.id,case_id=c.id,case_name=c.name,status="passed",expected_status=200,duration_ms=5),TestResult(run_id=new.id,case_id=c.id,case_name=c.name,status="failed",expected_status=200,actual_status=500,duration_ms=6,error_message="500")]); case_id=c.id; db.commit(); db.close()
    r=client.get("/api/v1/analytics/regressions"); assert r.status_code==200 and r.json()[0]["case_id"]==case_id


def test_case_duration_trends_average_samples(client):
    db=SessionLocal(); s=TestSuite(name="Duration"); db.add(s); db.flush(); c=TestCase(suite_id=s.id,name="Slow",target_path="/slow"); db.add(c); db.flush()
    for duration in (100,300):
        run=TestRun(suite_id=s.id,target_url="https://example.com",status="completed",total=1,passed=1,failed=0); db.add(run); db.flush()
        db.add(TestResult(run_id=run.id,case_id=c.id,case_name=c.name,status="passed",expected_status=200,actual_status=200,duration_ms=duration))
    db.commit(); db.close(); data=client.get("/api/v1/analytics/case-duration-trends").json()
    assert data[0]["sample_count"]==2 and data[0]["average_duration_ms"]==200

def test_execution_calendar_returns_requested_days(client):
    data=client.get("/api/v1/analytics/execution-calendar?days=7")
    assert data.status_code==200 and len(data.json())==7 and data.json()[0]["date"]


def test_status_mismatch_report_returns_unexpected_code(client):
    db=SessionLocal(); s=TestSuite(name="Mismatch"); db.add(s); db.flush(); run=TestRun(suite_id=s.id,target_url="https://example.com",status="completed_with_failures",total=1,passed=0,failed=1); db.add(run); db.flush()
    db.add(TestResult(run_id=run.id,case_id=9,case_name="Bad response",status="failed",expected_status=200,actual_status=503,duration_ms=1)); db.commit(); db.close()
    data=client.get("/api/v1/analytics/status-mismatches").json(); assert len(data)==1 and data[0]["actual_status"]==503


def test_suite_comparison_validates_and_returns_both_suites(client):
    first=client.post("/api/v1/suites",json={"name":"Compare A"}).json(); second=client.post("/api/v1/suites",json={"name":"Compare B"}).json()
    response=client.get(f"/api/v1/analytics/suite-comparison?first_suite_id={first['id']}&second_suite_id={second['id']}")
    assert response.status_code==200 and response.json()["first"]["suite_id"]==first["id"]
    assert client.get(f"/api/v1/analytics/suite-comparison?first_suite_id={first['id']}&second_suite_id={first['id']}").status_code==422


def test_slow_execution_diagnostics_apply_threshold(client):
    db=SessionLocal(); s=TestSuite(name="Slow diagnostics"); db.add(s); db.flush(); run=TestRun(suite_id=s.id,target_url="https://example.com",status="completed",total=1,passed=1,failed=0); db.add(run); db.flush()
    db.add(TestResult(run_id=run.id,case_id=1,case_name="Slow check",status="passed",expected_status=200,actual_status=200,duration_ms=5000)); db.commit(); db.close()
    assert len(client.get("/api/v1/analytics/slow-executions?threshold_ms=4000").json())==1
    assert client.get("/api/v1/analytics/slow-executions?threshold_ms=6000").json()==[]


def test_recent_failures_support_pagination_and_case_filter(client):
    db=SessionLocal(); s=TestSuite(name="Failure feed"); db.add(s); db.flush(); run=TestRun(suite_id=s.id,target_url="https://example.com",status="completed_with_failures",total=2,passed=0,failed=2); db.add(run); db.flush()
    for name in ("Login failed","Checkout failed"):db.add(TestResult(run_id=run.id,case_id=1,case_name=name,status="failed",expected_status=200,actual_status=500,duration_ms=1))
    db.commit(); db.close(); data=client.get("/api/v1/analytics/recent-failures?limit=1&case_contains=Login").json()
    assert data["total"]==1 and data["items"][0]["case_name"]=="Login failed"


def test_endpoint_reliability_aggregates_case_paths(client):
    db=SessionLocal(); s=TestSuite(name="Endpoint reliability"); db.add(s); db.flush(); c=TestCase(suite_id=s.id,name="Health",target_path="/health"); db.add(c); db.flush()
    run=TestRun(suite_id=s.id,target_url="https://example.com",status="completed",total=1,passed=1,failed=0); db.add(run); db.flush()
    db.add(TestResult(run_id=run.id,case_id=c.id,case_name=c.name,status="passed",expected_status=200,actual_status=200,duration_ms=2)); db.commit(); db.close()
    data=client.get("/api/v1/analytics/endpoint-reliability").json(); assert data[0]["target_path"]=="/health" and data[0]["pass_rate"]==100


def test_run_integrity_flags_saved_result_count_mismatch(client):
    db=SessionLocal(); s=TestSuite(name="Integrity"); db.add(s); db.flush(); run=TestRun(suite_id=s.id,target_url="https://example.com",status="completed",total=2,passed=2,failed=0); db.add(run); db.flush()
    db.add(TestResult(run_id=run.id,case_id=1,case_name="Single",status="passed",expected_status=200,actual_status=200,duration_ms=1)); db.commit(); db.close()
    data=client.get("/api/v1/analytics/run-integrity").json(); assert data[0]["integrity_ok"] is False and "total_count_mismatch" in data[0]["issues"]


def test_case_execution_frequency_includes_never_executed_cases(client):
    suite=client.post("/api/v1/suites",json={"name":"Frequency suite"}).json()
    case=client.post("/api/v1/cases",json={"suite_id":suite["id"],"name":"Unrun case","target_path":"/unrun"}).json()
    data=client.get(f"/api/v1/analytics/case-execution-frequency?suite_id={suite['id']}").json()
    assert len(data)==1 and data[0]["case_id"]==case["id"] and data[0]["never_executed"] is True
