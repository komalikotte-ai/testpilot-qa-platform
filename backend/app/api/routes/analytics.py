from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, or_
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.entities import TestSuite, TestCase, TestRun, TestResult

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/summary")
def dashboard_summary(db: Session = Depends(get_db)):
    total_suites = db.scalar(select(func.count()).select_from(TestSuite)) or 0
    total_cases = db.scalar(select(func.count()).select_from(TestCase)) or 0
    total_runs = db.scalar(select(func.count()).select_from(TestRun)) or 0
    passed_checks = db.scalar(select(func.coalesce(func.sum(TestRun.passed), 0))) or 0
    failed_checks = db.scalar(select(func.coalesce(func.sum(TestRun.failed), 0))) or 0
    completed_checks = passed_checks + failed_checks
    pass_rate = round((passed_checks / completed_checks) * 100, 2) if completed_checks else 0
    return {
        "total_suites": total_suites,
        "total_cases": total_cases,
        "total_runs": total_runs,
        "passed_checks": passed_checks,
        "failed_checks": failed_checks,
        "pass_rate": pass_rate,
    }


@router.get("/suites")
def suite_analytics(db: Session = Depends(get_db)):
    suites = db.scalars(select(TestSuite).order_by(TestSuite.name)).all()
    rows = []
    for suite in suites:
        total_cases = db.scalar(
            select(func.count()).select_from(TestCase).where(TestCase.suite_id == suite.id)
        ) or 0
        total_runs = db.scalar(
            select(func.count()).select_from(TestRun).where(TestRun.suite_id == suite.id)
        ) or 0
        passed = db.scalar(
            select(func.coalesce(func.sum(TestRun.passed), 0)).where(TestRun.suite_id == suite.id)
        ) or 0
        failed = db.scalar(
            select(func.coalesce(func.sum(TestRun.failed), 0)).where(TestRun.suite_id == suite.id)
        ) or 0
        checks = passed + failed
        rows.append({
            "suite_id": suite.id,
            "suite_name": suite.name,
            "total_cases": total_cases,
            "total_runs": total_runs,
            "passed_checks": passed,
            "failed_checks": failed,
            "pass_rate": round(passed / checks * 100, 2) if checks else 0,
        })
    return rows


@router.get("/trend")
def execution_trend(
    days: int = Query(default=14, ge=1, le=90),
    db: Session = Depends(get_db),
):
    today = datetime.now(timezone.utc).date()
    start_day = today - timedelta(days=days - 1)
    runs = db.scalars(
        select(TestRun).where(TestRun.started_at >= datetime.combine(
            start_day, datetime.min.time(), tzinfo=timezone.utc
        )).order_by(TestRun.started_at)
    ).all()
    daily = {}
    for offset in range(days):
        day = start_day + timedelta(days=offset)
        daily[day.isoformat()] = {"date": day.isoformat(), "runs": 0, "passed_checks": 0, "failed_checks": 0}
    for run in runs:
        day_key = run.started_at.date().isoformat()
        if day_key in daily:
            daily[day_key]["runs"] += 1
            daily[day_key]["passed_checks"] += run.passed
            daily[day_key]["failed_checks"] += run.failed
    for item in daily.values():
        checks = item["passed_checks"] + item["failed_checks"]
        item["pass_rate"] = round(item["passed_checks"] / checks * 100, 2) if checks else 0
    return list(daily.values())


@router.get("/failure-hotspots")
def failure_hotspots(limit: int = Query(default=10, ge=1, le=50), db: Session = Depends(get_db)):
    rows = db.execute(
        select(
            TestResult.case_id,
            TestResult.case_name,
            func.count(TestResult.id).label("failure_count"),
            func.count(func.distinct(TestResult.run_id)).label("affected_runs"),
            func.max(TestRun.started_at).label("last_failed_at"),
        )
        .join(TestRun, TestResult.run_id == TestRun.id)
        .where(TestResult.status == "failed")
        .group_by(TestResult.case_id, TestResult.case_name)
        .order_by(func.count(TestResult.id).desc(), TestResult.case_name.asc())
        .limit(limit)
    ).all()
    return [{
        "case_id": row.case_id, "case_name": row.case_name,
        "failure_count": row.failure_count, "affected_runs": row.affected_runs,
        "last_failed_at": row.last_failed_at,
    } for row in rows]


@router.get("/flaky-cases")
def flaky_cases(limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)):
    recent_runs = select(TestRun.id).order_by(TestRun.started_at.desc()).limit(500).subquery()
    results = db.execute(
        select(TestResult.case_id, TestResult.case_name, TestResult.status, TestRun.started_at)
        .join(TestRun, TestResult.run_id == TestRun.id)
        .where(TestRun.id.in_(select(recent_runs.c.id)))
        .order_by(TestRun.started_at.desc())
    ).all()
    grouped = {}
    for case_id, case_name, status, started_at in results:
        item = grouped.setdefault(case_id, {
            "case_id": case_id, "case_name": case_name,
            "passed": 0, "failed": 0, "latest_run_at": started_at,
        })
        if status == "passed":
            item["passed"] += 1
        elif status == "failed":
            item["failed"] += 1
    flaky = []
    for item in grouped.values():
        total = item["passed"] + item["failed"]
        if item["passed"] and item["failed"]:
            item["runs_observed"] = total
            item["flaky_rate"] = round(min(item["passed"], item["failed"]) / total * 100, 2)
            flaky.append(item)
    return sorted(flaky, key=lambda item: (item["flaky_rate"], item["failed"]), reverse=True)[:limit]


@router.get("/slowest-cases")
def slowest_cases(
    limit: int = Query(default=10, ge=1, le=50),
    minimum_runs: int = Query(default=2, ge=1, le=100),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(
            TestResult.case_id,
            TestResult.case_name,
            func.count(TestResult.id).label("sample_count"),
            func.round(func.avg(TestResult.duration_ms), 2).label("average_duration_ms"),
            func.max(TestResult.duration_ms).label("maximum_duration_ms"),
        )
        .group_by(TestResult.case_id, TestResult.case_name)
        .having(func.count(TestResult.id) >= minimum_runs)
        .order_by(func.avg(TestResult.duration_ms).desc())
        .limit(limit)
    ).all()
    return [{
        "case_id": row.case_id, "case_name": row.case_name,
        "sample_count": row.sample_count,
        "average_duration_ms": float(row.average_duration_ms or 0),
        "maximum_duration_ms": row.maximum_duration_ms,
    } for row in rows]


@router.get("/status-codes")
def status_code_distribution(limit: int = Query(default=12, ge=1, le=50), db: Session = Depends(get_db)):
    from sqlalchemy import case
    rows = db.execute(select(TestResult.actual_status, func.count(TestResult.id).label("result_count"),
        func.sum(case((TestResult.status == "failed", 1), else_=0)).label("failed_count"))
        .group_by(TestResult.actual_status).order_by(func.count(TestResult.id).desc()).limit(limit)).all()
    total = sum(row.result_count for row in rows)
    return [{"actual_status": row.actual_status, "label": str(row.actual_status) if row.actual_status is not None else "No response",
        "result_count": row.result_count, "failed_count": int(row.failed_count or 0),
        "share_percent": round(row.result_count / total * 100, 2) if total else 0} for row in rows]


@router.get("/target-hosts")
def target_host_analytics(limit: int = Query(default=10, ge=1, le=50), db: Session = Depends(get_db)):
    from urllib.parse import urlparse
    runs = db.scalars(select(TestRun).order_by(TestRun.started_at.desc())).all()
    grouped = {}
    for run in runs:
        host = (urlparse(run.target_url).hostname or "unknown").lower()
        item = grouped.setdefault(host, {"host": host, "runs": 0, "passed_checks": 0, "failed_checks": 0, "failed_runs": 0})
        item["runs"] += 1; item["passed_checks"] += run.passed; item["failed_checks"] += run.failed
        item["failed_runs"] += int(run.failed > 0)
    rows = list(grouped.values())
    for item in rows:
        checks = item["passed_checks"] + item["failed_checks"]
        item["pass_rate"] = round(item["passed_checks"] / checks * 100, 2) if checks else 0
        item["failed_run_rate"] = round(item["failed_runs"] / item["runs"] * 100, 2) if item["runs"] else 0
    return sorted(rows, key=lambda item: (item["runs"], item["failed_run_rate"]), reverse=True)[:limit]


@router.get("/failure-categories")
def failure_category_analytics(limit: int = Query(default=10, ge=1, le=30), db: Session = Depends(get_db)):
    rows = db.execute(select(TestResult, TestRun.started_at).join(TestRun, TestResult.run_id == TestRun.id)
        .where(TestResult.status == "failed").order_by(TestRun.started_at.desc())).all()
    categories = {}
    for result, started_at in rows:
        message = (result.error_message or "").lower()
        if "timeout" in message or "timed out" in message:
            category = "timeout"
        elif result.actual_status is None:
            category = "network_or_navigation"
        elif result.actual_status >= 500:
            category = "server_error"
        elif result.actual_status >= 400:
            category = "client_error"
        elif result.actual_status != result.expected_status:
            category = "status_mismatch"
        else:
            category = "other"
        item = categories.setdefault(category, {"category": category, "failure_count": 0, "affected_cases": set(), "latest_failure_at": started_at})
        item["failure_count"] += 1; item["affected_cases"].add(result.case_id)
        if started_at > item["latest_failure_at"]:
            item["latest_failure_at"] = started_at
    output = [{"category": item["category"], "failure_count": item["failure_count"], "affected_cases": len(item["affected_cases"]), "latest_failure_at": item["latest_failure_at"]} for item in categories.values()]
    return sorted(output, key=lambda item: item["failure_count"], reverse=True)[:limit]


@router.get("/suite-stability")
def suite_stability(runs_per_suite: int = Query(default=10, ge=1, le=50), db: Session = Depends(get_db)):
    suites = db.scalars(select(TestSuite).order_by(TestSuite.name)).all()
    output = []
    for suite in suites:
        completed = db.scalars(select(TestRun).where(TestRun.suite_id == suite.id, TestRun.status != "running")
            .order_by(TestRun.started_at.desc(), TestRun.id.desc()).limit(runs_per_suite)).all()
        stable = sum(1 for run in completed if run.failed == 0)
        output.append({"suite_id": suite.id, "suite_name": suite.name, "runs_observed": len(completed),
            "stable_runs": stable, "unstable_runs": len(completed) - stable,
            "stability_rate": round(stable / len(completed) * 100, 2) if completed else 0})
    return output


@router.get("/coverage-gaps")
def test_coverage_gaps(suite_id: int | None = Query(default=None, ge=1), limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    query = (select(TestCase.id, TestCase.suite_id, TestSuite.name, TestCase.name, TestCase.target_path)
        .join(TestSuite, TestSuite.id == TestCase.suite_id)
        .where(~select(TestResult.id).where(TestResult.case_id == TestCase.id).exists())
        .order_by(TestSuite.name, TestCase.name))
    if suite_id is not None:
        query = query.where(TestCase.suite_id == suite_id)
    rows = db.execute(query.limit(limit)).all()
    return [{"case_id": row[0], "suite_id": row[1], "suite_name": row[2], "case_name": row[3], "target_path": row[4]} for row in rows]


@router.get("/regressions")
def regressions(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    rows=db.execute(select(TestResult,TestRun.started_at).join(TestRun,TestResult.run_id==TestRun.id).order_by(TestRun.started_at.desc(),TestResult.id.desc())).all()
    grouped={}
    for result,at in rows:
        history=grouped.setdefault(result.case_id,[])
        if len(history)<2: history.append((result,at))
    output=[]
    for case_id,h in grouped.items():
        if len(h)==2 and h[0][0].status=="failed" and h[1][0].status=="passed":
            output.append({"case_id":case_id,"case_name":h[0][0].case_name,"previous_run_at":h[1][1],"latest_run_at":h[0][1],"latest_error":h[0][0].error_message})
    return sorted(output,key=lambda x:x["latest_run_at"],reverse=True)[:limit]


@router.get("/case-duration-trends")
def case_duration_trends(limit:int=Query(default=20,ge=1,le=100),samples:int=Query(default=10,ge=2,le=50),db:Session=Depends(get_db)):
    rows=db.execute(select(TestResult,TestRun.started_at).join(TestRun,TestResult.run_id==TestRun.id).order_by(TestRun.started_at.desc())).all(); grouped={}
    for r,at in rows:
        item=grouped.setdefault(r.case_id,{"case_id":r.case_id,"case_name":r.case_name,"durations":[]})
        if len(item["durations"])<samples:item["durations"].append(r.duration_ms)
    out=[]
    for item in grouped.values():
        d=item["durations"]
        if len(d)>=2:out.append({"case_id":item["case_id"],"case_name":item["case_name"],"sample_count":len(d),"latest_duration_ms":d[0],"average_duration_ms":round(sum(d)/len(d),2),"minimum_duration_ms":min(d),"maximum_duration_ms":max(d),"duration_change_ms":d[0]-d[-1]})
    return sorted(out,key=lambda x:x["average_duration_ms"],reverse=True)[:limit]

@router.get("/execution-calendar")
def execution_calendar(days:int=Query(default=30,ge=1,le=180),db:Session=Depends(get_db)):
    today=datetime.now(timezone.utc).date(); start=today-timedelta(days=days-1)
    runs=db.scalars(select(TestRun).where(TestRun.started_at>=datetime.combine(start,datetime.min.time(),tzinfo=timezone.utc))).all()
    daily={(start+timedelta(days=i)).isoformat():{"date":(start+timedelta(days=i)).isoformat(),"runs":0,"passed":0,"failed":0} for i in range(days)}
    for run in runs:
        key=run.started_at.date().isoformat()
        if key in daily:daily[key]["runs"]+=1;daily[key]["passed"]+=run.passed;daily[key]["failed"]+=run.failed
    for item in daily.values():
        total=item["passed"]+item["failed"];item["pass_rate"]=round(item["passed"]/total*100,2) if total else 0
    return list(daily.values())


@router.get("/status-mismatches")
def status_mismatches(limit:int=Query(default=100,ge=1,le=500),suite_id:int|None=Query(default=None,ge=1),db:Session=Depends(get_db)):
    q=select(TestResult,TestRun).join(TestRun,TestResult.run_id==TestRun.id).where(TestResult.status=="failed",or_(TestResult.actual_status.is_(None),TestResult.actual_status!=TestResult.expected_status))
    if suite_id is not None:q=q.where(TestRun.suite_id==suite_id)
    rows=db.execute(q.order_by(TestRun.started_at.desc()).limit(limit)).all()
    return [{"run_id":run.id,"suite_id":run.suite_id,"case_id":r.case_id,"case_name":r.case_name,"expected_status":r.expected_status,"actual_status":r.actual_status,"started_at":run.started_at,"error_message":r.error_message} for r,run in rows]


@router.get("/suite-comparison")
def suite_comparison(first_suite_id:int=Query(ge=1),second_suite_id:int=Query(ge=1),db:Session=Depends(get_db)):
    from fastapi import HTTPException
    if first_suite_id==second_suite_id:raise HTTPException(422,"Choose two different suites")
    suites=db.scalars(select(TestSuite).where(TestSuite.id.in_([first_suite_id,second_suite_id]))).all(); by_id={s.id:s for s in suites}
    if len(by_id)!=2:raise HTTPException(404,"One or both suites were not found")
    output=[]
    for sid in (first_suite_id,second_suite_id):
        suite=by_id[sid]; runs=db.scalars(select(TestRun).where(TestRun.suite_id==sid,TestRun.status!="running")).all()
        passed=sum(r.passed for r in runs); failed=sum(r.failed for r in runs); checks=passed+failed
        cases=db.scalar(select(func.count()).select_from(TestCase).where(TestCase.suite_id==sid)) or 0
        output.append({"suite_id":sid,"suite_name":suite.name,"case_count":cases,"run_count":len(runs),"passed_checks":passed,"failed_checks":failed,"pass_rate":round(passed/checks*100,2) if checks else 0})
    return {"first":output[0],"second":output[1],"pass_rate_difference":round(output[0]["pass_rate"]-output[1]["pass_rate"],2)}


@router.get("/slow-executions")
def slow_executions(threshold_ms:int=Query(default=3000,ge=1,le=120000),limit:int=Query(default=50,ge=1,le=200),db:Session=Depends(get_db)):
    rows=db.execute(select(TestResult,TestRun.suite_id,TestRun.id,TestRun.started_at).join(TestRun,TestResult.run_id==TestRun.id).where(TestResult.duration_ms>=threshold_ms).order_by(TestResult.duration_ms.desc()).limit(limit)).all()
    return [{"run_id":rid,"suite_id":sid,"case_id":r.case_id,"case_name":r.case_name,"duration_ms":r.duration_ms,"status":r.status,"started_at":at,"threshold_ms":threshold_ms} for r,sid,rid,at in rows]


@router.get("/recent-failures")
def recent_failures(limit:int=Query(default=50,ge=1,le=200),offset:int=Query(default=0,ge=0),suite_id:int|None=Query(default=None,ge=1),case_contains:str|None=Query(default=None,min_length=1,max_length=160),db:Session=Depends(get_db)):
    q=select(TestResult,TestRun).join(TestRun,TestResult.run_id==TestRun.id).where(TestResult.status=="failed")
    if suite_id is not None:q=q.where(TestRun.suite_id==suite_id)
    if case_contains and case_contains.strip():q=q.where(TestResult.case_name.ilike("%"+case_contains.strip()+"%"))
    total=db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows=db.execute(q.order_by(TestRun.started_at.desc(),TestResult.id.desc()).limit(limit).offset(offset)).all()
    return {"total":total,"limit":limit,"offset":offset,"items":[{"run_id":run.id,"suite_id":run.suite_id,"target_url":run.target_url,"started_at":run.started_at,"case_id":r.case_id,"case_name":r.case_name,"expected_status":r.expected_status,"actual_status":r.actual_status,"duration_ms":r.duration_ms,"error_message":r.error_message} for r,run in rows]}


@router.get("/endpoint-reliability")
def endpoint_reliability(limit:int=Query(default=50,ge=1,le=200),db:Session=Depends(get_db)):
    rows=db.execute(select(TestCase.target_path,TestResult.status).join(TestResult,TestResult.case_id==TestCase.id)).all(); grouped={}
    for path,status_value in rows:
        item=grouped.setdefault(path,{"target_path":path,"checks":0,"passed":0,"failed":0});item["checks"]+=1
        if status_value=="passed":item["passed"]+=1
        elif status_value=="failed":item["failed"]+=1
    output=list(grouped.values())
    for item in output:item["pass_rate"]=round(item["passed"]/item["checks"]*100,2) if item["checks"] else 0
    return sorted(output,key=lambda x:(x["checks"],x["pass_rate"]),reverse=True)[:limit]


@router.get("/run-integrity")
def run_integrity(limit:int=Query(default=100,ge=1,le=500),db:Session=Depends(get_db)):
    runs=db.scalars(select(TestRun).order_by(TestRun.started_at.desc(),TestRun.id.desc()).limit(limit)).all(); output=[]
    for run in runs:
        total=db.scalar(select(func.count()).select_from(TestResult).where(TestResult.run_id==run.id)) or 0
        passed=db.scalar(select(func.count()).select_from(TestResult).where(TestResult.run_id==run.id,TestResult.status=="passed")) or 0
        failed=db.scalar(select(func.count()).select_from(TestResult).where(TestResult.run_id==run.id,TestResult.status=="failed")) or 0
        issues=[]
        if run.total!=total:issues.append("total_count_mismatch")
        if run.passed!=passed:issues.append("passed_count_mismatch")
        if run.failed!=failed:issues.append("failed_count_mismatch")
        if run.total!=run.passed+run.failed:issues.append("summary_total_mismatch")
        output.append({"run_id":run.id,"stored_total":run.total,"actual_total":total,"stored_passed":run.passed,"actual_passed":passed,"stored_failed":run.failed,"actual_failed":failed,"integrity_ok":not issues,"issues":issues})
    return output


@router.get("/case-execution-frequency")
def case_execution_frequency(suite_id:int|None=Query(default=None,ge=1),limit:int=Query(default=100,ge=1,le=500),db:Session=Depends(get_db)):
    q=select(TestCase).order_by(TestCase.suite_id,TestCase.name)
    if suite_id is not None:q=q.where(TestCase.suite_id==suite_id)
    output=[]
    for case in db.scalars(q.limit(limit)).all():
        count=db.scalar(select(func.count()).select_from(TestResult).where(TestResult.case_id==case.id)) or 0
        latest=db.scalar(select(func.max(TestRun.started_at)).join(TestResult,TestResult.run_id==TestRun.id).where(TestResult.case_id==case.id))
        output.append({"case_id":case.id,"suite_id":case.suite_id,"case_name":case.name,"target_path":case.target_path,"execution_count":count,"last_executed_at":latest,"never_executed":count==0})
    return sorted(output,key=lambda x:(x["execution_count"],x["case_name"]))


@router.get("/case-duration-percentiles")
def case_duration_percentiles(
    minimum_samples: int = Query(default=3, ge=1, le=1000),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Summarize per-case latency distribution using nearest-rank percentiles."""
    from collections import defaultdict
    from math import ceil

    rows = db.execute(
        select(TestResult.case_id, TestResult.case_name, TestResult.duration_ms)
        .where(TestResult.duration_ms >= 0)
        .order_by(TestResult.case_id, TestResult.duration_ms)
    ).all()
    samples = defaultdict(list)
    names = {}
    for case_id, case_name, duration_ms in rows:
        samples[case_id].append(duration_ms)
        names[case_id] = case_name

    summaries = []
    for case_id, durations in samples.items():
        if len(durations) < minimum_samples:
            continue
        ordered = sorted(durations)

        def percentile(percent):
            index = max(0, ceil(percent * len(ordered)) - 1)
            return ordered[index]

        summaries.append({
            "case_id": case_id,
            "case_name": names[case_id],
            "sample_count": len(ordered),
            "minimum_duration_ms": ordered[0],
            "median_duration_ms": percentile(0.50),
            "p90_duration_ms": percentile(0.90),
            "p95_duration_ms": percentile(0.95),
            "maximum_duration_ms": ordered[-1],
            "average_duration_ms": round(sum(ordered) / len(ordered), 2),
        })
    summaries.sort(key=lambda item: (item["p95_duration_ms"], item["sample_count"]), reverse=True)
    return summaries[:limit]


@router.get("/suite-latest-runs")
def suite_latest_runs(db: Session = Depends(get_db)):
    """Return each suite with its latest run, including suites that have never run."""
    # Explicitly correlate only TestSuite. TestRun also appears in the
    # outer query's LEFT JOIN, so implicit correlation removes the inner
    # FROM clause on SQLAlchemy 2.x.
    latest_run_id = (
        select(func.max(TestRun.id))
        .where(TestRun.suite_id == TestSuite.id)
        .correlate(TestSuite)
        .scalar_subquery()
    )
    rows = db.execute(
        select(TestSuite, TestRun)
        .outerjoin(TestRun, TestRun.id == latest_run_id)
        .order_by(TestSuite.name.asc())
    ).all()

    response = []
    for suite, run in rows:
        response.append({
            "suite_id": suite.id,
            "suite_name": suite.name,
            "latest_run": None if run is None else {
                "run_id": run.id,
                "status": run.status,
                "started_at": run.started_at,
                "target_url": run.target_url,
                "total": run.total,
                "passed": run.passed,
                "failed": run.failed,
                "pass_rate": round(run.passed / (run.passed + run.failed) * 100, 2)
                if run.passed + run.failed else 0,
            },
        })
    return response


@router.get("/failure-streaks")
def case_failure_streaks(
    minimum_streak: int = Query(default=1, ge=1, le=100),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Find cases whose latest consecutive executions have failed."""
    rows = db.execute(
        select(
            TestResult.case_id,
            TestResult.case_name,
            TestResult.status,
            TestRun.started_at,
            TestRun.id.label("run_id"),
            TestResult.error_message,
        )
        .join(TestRun, TestResult.run_id == TestRun.id)
        .order_by(TestResult.case_id.asc(), TestRun.started_at.desc(), TestRun.id.desc())
    ).all()

    grouped = {}
    for row in rows:
        item = grouped.setdefault(row.case_id, {
            "case_id": row.case_id,
            "case_name": row.case_name,
            "consecutive_failures": 0,
            "latest_run_at": row.started_at,
            "latest_run_id": row.run_id,
            "latest_error": row.error_message,
            "streak_open": True,
        })
        if not item["streak_open"]:
            continue
        if row.status == "failed":
            item["consecutive_failures"] += 1
            item["latest_error"] = item["latest_error"] or row.error_message
        else:
            item["streak_open"] = False

    results = [
        {key: value for key, value in item.items() if key != "streak_open"}
        for item in grouped.values()
        if item["consecutive_failures"] >= minimum_streak
    ]
    results.sort(
        key=lambda item: (item["consecutive_failures"], item["latest_run_at"]),
        reverse=True,
    )
    return results[:limit]


@router.get("/trend-comparison")
def compare_execution_periods(
    current_days: int = Query(default=7, ge=1, le=90),
    db: Session = Depends(get_db),
):
    """Compare the latest N calendar days with the immediately preceding N days."""
    from datetime import datetime, timedelta, timezone

    today = datetime.now(timezone.utc).date()
    current_start = today - timedelta(days=current_days - 1)
    previous_start = current_start - timedelta(days=current_days)
    current_start_dt = datetime.combine(current_start, datetime.min.time(), tzinfo=timezone.utc)
    previous_start_dt = datetime.combine(previous_start, datetime.min.time(), tzinfo=timezone.utc)
    current_end_dt = datetime.combine(today + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)

    def aggregate(start, end):
        runs = db.scalars(
            select(TestRun).where(TestRun.started_at >= start, TestRun.started_at < end)
        ).all()
        passed = sum(run.passed for run in runs)
        failed = sum(run.failed for run in runs)
        checks = passed + failed
        return {
            "run_count": len(runs),
            "passed_checks": passed,
            "failed_checks": failed,
            "pass_rate": round(passed / checks * 100, 2) if checks else 0,
        }

    current = aggregate(current_start_dt, current_end_dt)
    previous = aggregate(previous_start_dt, current_start_dt)
    return {
        "current_period": {
            "start_date": current_start.isoformat(),
            "end_date": today.isoformat(),
            **current,
        },
        "previous_period": {
            "start_date": previous_start.isoformat(),
            "end_date": (current_start - timedelta(days=1)).isoformat(),
            **previous,
        },
        "changes": {
            "run_count": current["run_count"] - previous["run_count"],
            "passed_checks": current["passed_checks"] - previous["passed_checks"],
            "failed_checks": current["failed_checks"] - previous["failed_checks"],
            "pass_rate_percentage_points": round(current["pass_rate"] - previous["pass_rate"], 2),
        },
    }


@router.get("/suite-execution-trends")
def suite_execution_trends(
    days: int = Query(default=14, ge=1, le=90),
    suite_limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Return zero-filled daily run and outcome trends for each suite."""
    from collections import defaultdict
    from datetime import date, timedelta, timezone

    today = datetime.now(timezone.utc).date()
    start_day = today - timedelta(days=days - 1)
    suites = db.scalars(
        select(TestSuite).order_by(TestSuite.name.asc()).limit(suite_limit)
    ).all()
    runs = db.scalars(
        select(TestRun)
        .where(TestRun.started_at >= datetime.combine(start_day, datetime.min.time(), tzinfo=timezone.utc))
        .order_by(TestRun.started_at.asc())
    ).all()

    by_suite_day = defaultdict(list)
    for run in runs:
        by_suite_day[(run.suite_id, run.started_at.date())].append(run)

    response = []
    for suite in suites:
        points = []
        for offset in range(days):
            day = start_day + timedelta(days=offset)
            day_runs = by_suite_day[(suite.id, day)]
            passed = sum(run.passed for run in day_runs)
            failed = sum(run.failed for run in day_runs)
            checks = passed + failed
            points.append({
                "date": day.isoformat(),
                "runs": len(day_runs),
                "passed_checks": passed,
                "failed_checks": failed,
                "pass_rate": round(passed / checks * 100, 2) if checks else 0,
            })
        response.append({
            "suite_id": suite.id,
            "suite_name": suite.name,
            "points": points,
        })
    return response


@router.get("/failure-fingerprints")
def failure_fingerprints(
    limit: int = Query(default=20, ge=1, le=100),
    minimum_occurrences: int = Query(default=2, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """Group repeated failure messages after normalizing volatile values."""
    import hashlib
    import re
    from collections import defaultdict

    rows = db.execute(
        select(
            TestResult.case_id,
            TestResult.case_name,
            TestResult.error_message,
            TestRun.id.label("run_id"),
            TestRun.started_at,
        )
        .join(TestRun, TestResult.run_id == TestRun.id)
        .where(TestResult.status == "failed")
        .order_by(TestRun.started_at.desc())
    ).all()

    groups = {}
    for row in rows:
        raw_message = (row.error_message or "Unspecified test failure").strip()
        normalized = re.sub(r"https?://\S+", "<url>", raw_message, flags=re.IGNORECASE)
        normalized = re.sub(r"\b[0-9a-f]{8}-[0-9a-f-]{27,}\b", "<id>", normalized, flags=re.IGNORECASE)
        normalized = re.sub(r"\b\d+\b", "<n>", normalized)
        normalized = re.sub(r"\s+", " ", normalized).strip().lower()
        fingerprint = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
        item = groups.setdefault(fingerprint, {
            "fingerprint": fingerprint,
            "normalized_message": normalized,
            "sample_message": raw_message[:500],
            "occurrences": 0,
            "case_ids": set(),
            "case_names": set(),
            "run_ids": set(),
            "last_seen_at": row.started_at,
        })
        item["occurrences"] += 1
        item["case_ids"].add(row.case_id)
        item["case_names"].add(row.case_name)
        item["run_ids"].add(row.run_id)

    results = []
    for item in groups.values():
        if item["occurrences"] < minimum_occurrences:
            continue
        results.append({
            **{key: value for key, value in item.items() if key not in {"case_ids", "case_names", "run_ids"}},
            "affected_cases": len(item["case_ids"]),
            "affected_runs": len(item["run_ids"]),
            "case_names": sorted(item["case_names"]),
        })
    results.sort(key=lambda item: (item["occurrences"], item["last_seen_at"]), reverse=True)
    return results[:limit]


@router.get("/suite-run-duration-statistics")
def suite_run_duration_statistics(
    minimum_runs: int = Query(default=2, ge=1, le=1000),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Aggregate case execution time into per-run and per-suite duration statistics."""
    from collections import defaultdict
    from math import ceil

    rows = db.execute(
        select(TestRun.suite_id, TestRun.id, TestResult.duration_ms)
        .join(TestResult, TestResult.run_id == TestRun.id)
        .where(TestResult.duration_ms >= 0)
        .order_by(TestRun.suite_id, TestRun.id)
    ).all()
    run_durations = defaultdict(int)
    for suite_id, run_id, duration_ms in rows:
        run_durations[(suite_id, run_id)] += duration_ms

    suite_samples = defaultdict(list)
    for (suite_id, _run_id), duration_ms in run_durations.items():
        suite_samples[suite_id].append(duration_ms)

    suite_names = dict(db.execute(select(TestSuite.id, TestSuite.name)).all())
    summaries = []
    for suite_id, durations in suite_samples.items():
        if len(durations) < minimum_runs:
            continue
        ordered = sorted(durations)

        def percentile(percent):
            return ordered[max(0, ceil(percent * len(ordered)) - 1)]

        summaries.append({
            "suite_id": suite_id,
            "suite_name": suite_names.get(suite_id, f"Suite {suite_id}"),
            "runs_measured": len(ordered),
            "minimum_duration_ms": ordered[0],
            "median_duration_ms": percentile(0.50),
            "p90_duration_ms": percentile(0.90),
            "maximum_duration_ms": ordered[-1],
            "average_duration_ms": round(sum(ordered) / len(ordered), 2),
        })
    summaries.sort(key=lambda item: (item["p90_duration_ms"], item["runs_measured"]), reverse=True)
    return summaries[:limit]


@router.get("/case-execution-freshness")
def case_execution_freshness(
    stale_after_days: int = Query(default=30, ge=1, le=365),
    suite_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
):
    """Identify test cases that have never run or have not run within the freshness window."""
    from datetime import datetime, timedelta, timezone

    query = (
        select(
            TestCase.id,
            TestCase.suite_id,
            TestCase.name,
            TestCase.target_path,
            func.max(TestRun.started_at).label("last_executed_at"),
            func.count(TestResult.id).label("execution_count"),
        )
        .outerjoin(TestResult, TestResult.case_id == TestCase.id)
        .outerjoin(TestRun, TestRun.id == TestResult.run_id)
        .group_by(TestCase.id, TestCase.suite_id, TestCase.name, TestCase.target_path)
        .order_by(TestCase.suite_id.asc(), TestCase.name.asc())
    )
    if suite_id is not None:
        query = query.where(TestCase.suite_id == suite_id)

    cutoff = datetime.now(timezone.utc) - timedelta(days=stale_after_days)
    stale_cases = []
    for row in db.execute(query).all():
        last_run = row.last_executed_at
        if last_run is not None and last_run.tzinfo is None:
            last_run = last_run.replace(tzinfo=timezone.utc)
        is_never_executed = last_run is None
        if not is_never_executed and last_run >= cutoff:
            continue
        stale_cases.append({
            "case_id": row.id,
            "suite_id": row.suite_id,
            "case_name": row.name,
            "target_path": row.target_path,
            "execution_count": row.execution_count,
            "last_executed_at": last_run,
            "never_executed": is_never_executed,
            "days_since_last_execution": None if is_never_executed else max(
                0, (datetime.now(timezone.utc) - last_run).days
            ),
        })
    return {
        "stale_after_days": stale_after_days,
        "total_stale_cases": len(stale_cases),
        "items": stale_cases,
    }
