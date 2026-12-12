import { ChangeEvent, FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { api } from "./api";
import QualityGatesPanel from "./QualityGatesPanel";
import CaseRiskPanel from "./CaseRiskPanel";
import DurationBudgetPanel from "./DurationBudgetPanel";
import type { Suite, TestCase, TestRun, DashboardSummary, SuiteAnalytics, RunComparison, RunTrendPoint, SearchResult, FailureHotspot, FlakyCase, SlowCase, StatusCodeMetric, TargetHostMetric, FailureCategoryMetric, SuiteStabilityMetric, CoverageGap } from "./types";

type Tab = "overview" | "suites" | "cases" | "runs" | "quality" | "risk" | "budgets";

export default function App() {
  const [tab, setTab] = useState<Tab>("overview");
  const [suites, setSuites] = useState<Suite[]>([]);
  const [cases, setCases] = useState<TestCase[]>([]);
  const [runs, setRuns] = useState<TestRun[]>([]);
  const [hasMoreRuns, setHasMoreRuns] = useState(false);
  const [loadingMoreRuns, setLoadingMoreRuns] = useState(false);
  const [summary, setSummary] = useState<DashboardSummary>({ total_suites: 0, total_cases: 0, total_runs: 0, passed_checks: 0, failed_checks: 0, pass_rate: 0 });
  const [suiteAnalytics, setSuiteAnalytics] = useState<SuiteAnalytics[]>([]);
  const [runTrend, setRunTrend] = useState<RunTrendPoint[]>([]);
  const [failureHotspots, setFailureHotspots] = useState<FailureHotspot[]>([]);
  const [flakyCases, setFlakyCases] = useState<FlakyCase[]>([]);
  const [slowCases, setSlowCases] = useState<SlowCase[]>([]);
  const [statusCodes, setStatusCodes] = useState<StatusCodeMetric[]>([]);
  const [targetHosts, setTargetHosts] = useState<TargetHostMetric[]>([]);
  const [failureCategories, setFailureCategories] = useState<FailureCategoryMetric[]>([]);
  const [suiteStability, setSuiteStability] = useState<SuiteStabilityMetric[]>([]);
  const [coverageGaps, setCoverageGaps] = useState<CoverageGap[]>([]);
  const [selectedSuite, setSelectedSuite] = useState<number | "">("");
  const [suiteName, setSuiteName] = useState("");
  const [suiteSearch, setSuiteSearch] = useState("");
  const [suiteDescription, setSuiteDescription] = useState("");
  const [editingSuiteId, setEditingSuiteId] = useState<number | null>(null);
  const [editSuiteName, setEditSuiteName] = useState("");
  const [editSuiteDescription, setEditSuiteDescription] = useState("");
  const [caseName, setCaseName] = useState("");
  const [caseDescription, setCaseDescription] = useState("");
  const [casePath, setCasePath] = useState("/");
  const [expectedStatus, setExpectedStatus] = useState(200);
  const [caseSearch, setCaseSearch] = useState("");
  const [caseStatusFilter, setCaseStatusFilter] = useState("all");
  const [selectedCaseIds, setSelectedCaseIds] = useState<number[]>([]);
  const [runSuiteFilter, setRunSuiteFilter] = useState("all");
  const [runStatusFilter, setRunStatusFilter] = useState("all");
  const [runTargetSearch, setRunTargetSearch] = useState("");
  const [runDateFrom, setRunDateFrom] = useState("");
  const [runDateTo, setRunDateTo] = useState("");
  const [selectedRunIds, setSelectedRunIds] = useState<number[]>([]);
  const [compareFirst, setCompareFirst] = useState("");
  const [compareSecond, setCompareSecond] = useState("");
  const [runComparison, setRunComparison] = useState<RunComparison | null>(null);
  const [resultStatus, setResultStatus] = useState("");
  const [resultCaseSearch, setResultCaseSearch] = useState("");
  const [resultMatches, setResultMatches] = useState<SearchResult[]>([]);
  const [editingCaseId, setEditingCaseId] = useState<number | null>(null);
  const [caseHistory, setCaseHistory] = useState<Record<number, Array<{run_id:number;started_at:string;target_url:string;run_status:string;status:string;expected_status:number;actual_status:number|null;duration_ms:number;error_message:string}>>>({});
  const [editCaseName, setEditCaseName] = useState("");
  const [editCaseDescription, setEditCaseDescription] = useState("");
  const [editCasePath, setEditCasePath] = useState("/");
  const [editExpectedStatus, setEditExpectedStatus] = useState(200);
  const [targetUrl, setTargetUrl] = useState("https://example.com");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [apiHealthy, setApiHealthy] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const [suiteData, caseData, runData, health, summaryData, suiteAnalyticsData, trendData, hotspotData, flakyData, slowData, statusCodeData, targetHostData, failureCategoryData, suiteStabilityData, coverageGapData] = await Promise.all([
        api.suites(), api.cases(), api.runs(50, 0), api.health(), api.dashboardSummary(), api.suiteAnalytics(), api.runTrend(), api.failureHotspots(), api.flakyCases(), api.slowestCases(), api.statusCodeDistribution(), api.targetHostAnalytics(), api.failureCategoryAnalytics(), api.suiteStability(), api.coverageGaps(),
      ]);
      setSuites(suiteData);
      setCases(caseData);
      setRuns(runData);
      setHasMoreRuns(runData.length === 50);
      setSummary(summaryData);
      setSuiteAnalytics(suiteAnalyticsData);
      setRunTrend(trendData);
      setFailureHotspots(hotspotData);
      setFlakyCases(flakyData);
      setSlowCases(slowData);
      setStatusCodes(statusCodeData);
      setTargetHosts(targetHostData);
      setFailureCategories(failureCategoryData);
      setSuiteStability(suiteStabilityData);
      setCoverageGaps(coverageGapData);
      setApiHealthy(health.status === "healthy");
      setSelectedSuite((current) => current || suiteData[0]?.id || "");
      setError("");
    } catch (err) {
      setApiHealthy(false);
      setError(err instanceof Error ? err.message : "Unable to connect to API");
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const selectedCases = useMemo(
    () => cases.filter((item) => item.suite_id === Number(selectedSuite)),
    [cases, selectedSuite],
  );
  const visibleCases = useMemo(() => selectedCases.filter((item) => {
    const term = caseSearch.trim().toLowerCase();
    const matchesSearch = !term || [item.name, item.description, item.target_path].some((value) => value.toLowerCase().includes(term));
    const matchesStatus = caseStatusFilter === "all" || item.expected_status === Number(caseStatusFilter);
    return matchesSearch && matchesStatus;
  }), [selectedCases, caseSearch, caseStatusFilter]);

  async function perform(action: () => Promise<unknown>, success: string) {
    setBusy(true); setError(""); setNotice("");
    try { await action(); await refresh(); setNotice(success); }
    catch (err) { setError(err instanceof Error ? err.message : "Something went wrong"); }
    finally { setBusy(false); }
  }

  async function importSuiteJson(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0]; event.currentTarget.value = ""; if (!file) return;
    try { const payload: unknown = JSON.parse(await file.text()); await perform(() => api.importSuiteJson(payload), "Suite backup imported with its test cases."); }
    catch (err) { setError(err instanceof Error ? err.message : "Unable to import suite backup."); }
  }

  function createSuite(event: FormEvent) {
    event.preventDefault();
    if (!suiteName.trim()) return;
    void perform(() => api.createSuite({ name: suiteName, description: suiteDescription }), "Test suite created.");
    setSuiteName(""); setSuiteDescription("");
  }

  function startSuiteEdit(suite: Suite) {
    setEditingSuiteId(suite.id);
    setEditSuiteName(suite.name);
    setEditSuiteDescription(suite.description);
  }

  function saveSuiteEdit(event: FormEvent) {
    event.preventDefault();
    if (editingSuiteId === null) return;
    void perform(() => api.updateSuite(editingSuiteId, { name: editSuiteName, description: editSuiteDescription }), "Test suite updated.");
    setEditingSuiteId(null);
  }

  function createCase(event: FormEvent) {
    event.preventDefault();
    if (!selectedSuite || !caseName.trim()) return;
    void perform(() => api.createCase({
      suite_id: Number(selectedSuite), name: caseName, description: caseDescription,
      target_path: casePath, expected_status: expectedStatus,
    }), "Test case created.");
    setCaseName(""); setCaseDescription("");
  }

  async function importCasesCsv(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!file) return;
    try {
      const content = await file.text();
      if (!content.trim()) throw new Error("The CSV file is empty.");
      await perform(() => api.importCasesCsv(content, selectedSuite ? Number(selectedSuite) : undefined), "CSV test cases imported.");
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to import CSV file."); }
  }

  async function importCases(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (!file) return;
    try {
      const parsed: unknown = JSON.parse(await file.text());
      if (!Array.isArray(parsed) || parsed.length === 0 || parsed.length > 100) {
        throw new Error("Choose a JSON array containing 1 to 100 test cases.");
      }
      const payload = parsed.map((item) => {
        if (!item || typeof item !== "object") throw new Error("Each test case must be a JSON object.");
        const record = item as Record<string, unknown>;
        if (typeof record.name !== "string" || typeof record.target_path !== "string" || typeof record.expected_status !== "number") {
          throw new Error("Each case needs name, target_path, and expected_status fields.");
        }
        return { suite_id: Number(record.suite_id || selectedSuite), name: record.name, description: typeof record.description === "string" ? record.description : "", target_path: record.target_path, expected_status: record.expected_status };
      });
      if (payload.some((item) => !Number.isInteger(item.suite_id) || item.suite_id < 1)) throw new Error("Select a suite or include a valid suite_id in every case.");
      await perform(() => api.bulkCreateCases(payload), `${payload.length} test case(s) imported.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to import JSON file.");
    }
  }

  function toggleCaseSelection(id: number, checked: boolean) {
    setSelectedCaseIds((current) => checked ? [...new Set([...current, id])] : current.filter((item) => item !== id));
  }

  function deleteSelectedCases() {
    if (selectedCaseIds.length === 0) return;
    if (!confirm(`Delete ${selectedCaseIds.length} selected test case(s)? This cannot be undone.`)) return;
    const ids = [...selectedCaseIds];
    void perform(() => api.bulkDeleteCases(ids), `${ids.length} test case(s) deleted.`);
    setSelectedCaseIds([]);
  }

  function startCaseEdit(item: TestCase) {
    setEditingCaseId(item.id);
    setEditCaseName(item.name);
    setEditCaseDescription(item.description);
    setEditCasePath(item.target_path);
    setEditExpectedStatus(item.expected_status);
  }

  function saveCaseEdit(event: FormEvent) {
    event.preventDefault();
    if (editingCaseId === null) return;
    void perform(() => api.updateCase(editingCaseId, {
      name: editCaseName, description: editCaseDescription,
      target_path: editCasePath, expected_status: editExpectedStatus,
    }), "Test case updated.");
    setEditingCaseId(null);
  }

  function runSuite() {
    if (!selectedSuite) { setError("Create or select a suite first."); return; }
    if (selectedCases.length === 0) { setError("Add at least one test case to this suite."); return; }
    void perform(() => api.execute(Number(selectedSuite), targetUrl), "Suite execution finished.");
    setTab("runs");
  }

  function toggleRunSelection(id: number, checked: boolean) {
    setSelectedRunIds((current) => checked ? [...new Set([...current, id])] : current.filter((value) => value !== id));
  }

  function deleteSelectedRuns() {
    if (!selectedRunIds.length || !confirm(`Delete ${selectedRunIds.length} selected runs and their saved results? This cannot be undone.`)) return;
    const ids = [...selectedRunIds];
    void perform(() => api.bulkDeleteRuns(ids), `${ids.length} run(s) deleted.`);
    setSelectedRunIds([]);
  }

  async function loadMoreRuns() {
    if (loadingMoreRuns || !hasMoreRuns) return;
    setLoadingMoreRuns(true);
    try {
      const nextPage = await api.runs(50, runs.length);
      setRuns((current) => [...current, ...nextPage]);
      setHasMoreRuns(nextPage.length === 50);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load more runs."); }
    finally { setLoadingMoreRuns(false); }
  }

  const visibleRuns = useMemo(() => runs.filter((run) => {
    const matchesSuite = runSuiteFilter === "all" || run.suite_id === Number(runSuiteFilter);
    const matchesStatus = runStatusFilter === "all" || (runStatusFilter === "failed" ? run.failed > 0 : run.status === runStatusFilter);
    const matchesTarget = !runTargetSearch.trim() || run.target_url.toLowerCase().includes(runTargetSearch.trim().toLowerCase());
    const runDay = run.started_at.slice(0, 10);
    const matchesFrom = !runDateFrom || runDay >= runDateFrom;
    const matchesTo = !runDateTo || runDay <= runDateTo;
    return matchesSuite && matchesStatus && matchesTarget && matchesFrom && matchesTo;
  }), [runs, runSuiteFilter, runStatusFilter, runTargetSearch, runDateFrom, runDateTo]);

  const totalPassed = summary.passed_checks;
  const totalFailed = summary.failed_checks;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark">T</div><div><strong>TestPilot</strong><span>QUALITY CONTROL</span></div></div>
        <div className="workspace-label">WORKSPACE</div>
        <nav>
          {(["overview", "suites", "cases", "runs", "quality", "risk", "budgets"] as Tab[]).map((item) => (
            <button key={item} className={tab === item ? "nav-item active" : "nav-item"} onClick={() => setTab(item)}>
              <span className="nav-icon">{({ overview: "▦", suites: "▤", cases: "☷", runs: "◷", quality: "✓", risk: "!", budgets: "◴" })[item]}</span>
              {({ overview: "Overview", suites: "Test suites", cases: "Test cases", runs: "Test runs", quality: "Quality gates", risk: "Case risk", budgets: "Duration budgets" })[item]}
              {item === "runs" && runs.length > 0 && <span className="nav-count">{runs.length}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom"><div className="api-indicator"><i className={apiHealthy ? "online" : "offline"} /> API {apiHealthy ? "connected" : "disconnected"}</div><span>TestPilot MVP · v1.0</span></div>
      </aside>

      <main className="main-content">
        <header className="topbar"><div><span className="breadcrumb">Workspace</span><span className="crumb-sep">/</span><strong>{tab === "overview" ? "Overview" : tab === "suites" ? "Test suites" : tab === "cases" ? "Test cases" : tab === "quality" ? "Quality gates" : tab === "risk" ? "Case risk" : tab === "budgets" ? "Duration budgets" : "Test runs"}</strong></div><button className="refresh-btn" onClick={() => void refresh()}>↻ Refresh</button></header>
        <section className="page">
          <div className="page-heading"><div><div className="eyebrow">QUALITY ASSURANCE / CONTROL CENTER</div><h1>{tab === "overview" ? "Testing overview" : tab === "suites" ? "Test suites" : tab === "cases" ? "Test cases" : tab === "quality" ? "Release quality gates" : tab === "risk" ? "Test case risk register" : tab === "budgets" ? "Suite execution budgets" : "Execution history"}</h1><p>Manage automated checks and track the quality of your applications.</p></div><div className="date-chip">● &nbsp; Live workspace</div></div>

          {error && <div className="alert error">{error}<button onClick={() => setError("")}>×</button></div>}
          {notice && <div className="alert success">{notice}<button onClick={() => setNotice("")}>×</button></div>}

          {tab === "overview" && <>
            <div className="stats-grid">
              <Stat label="TEST SUITES" value={summary.total_suites} detail="Configured collections" icon="▤" />
              <Stat label="TEST CASES" value={summary.total_cases} detail="Available checks" icon="☷" />
              <Stat label="PASSED CHECKS" value={totalPassed} detail="Across recorded runs" icon="✓" />
              <Stat label="FAILED CHECKS" value={totalFailed} detail="Require attention" icon="!" />
              <Stat label="PASS RATE" value={Math.round(summary.pass_rate)} detail={`${summary.total_runs} recorded runs · percent`} icon="%" />
            </div>
            <section className="panel"><PanelTitle title="Untested case coverage gaps" subtitle="Configured test cases that have never produced a saved result" />
              {coverageGaps.length === 0 ? <Empty title="All cases have execution history" text="Every configured case has at least one saved result, or no cases exist." /> : <div className="suite-list">{coverageGaps.map((item) => <div className="suite-card" key={item.case_id}><div className="suite-info"><strong>{item.case_name}</strong><span>{item.suite_name} · {item.target_path}</span></div><button className="small-btn" onClick={() => { setSelectedSuite(item.suite_id); setTab("cases"); }}>View case suite</button></div>)}</div>}
            </section>
            <section className="panel"><PanelTitle title="Recent suite stability" subtitle="Share of recent completed runs with no failed checks" />
              {suiteStability.length === 0 ? <Empty title="No suites available" text="Create a suite to track execution stability." /> : <div className="suite-list">{suiteStability.map((item) => <div className="suite-card" key={item.suite_id}><div className="suite-info"><strong>{item.suite_name}</strong><span>{item.stable_runs} stable · {item.unstable_runs} unstable from {item.runs_observed} run(s)</span></div><strong>{item.stability_rate}%</strong></div>)}</div>}
            </section>
            <section className="panel"><PanelTitle title="Failure categories" subtitle="Classified failure patterns to help prioritize fixes" />
              {failureCategories.length === 0 ? <Empty title="No failure categories yet" text="Failure patterns appear after failed checks are recorded." /> : <div className="suite-list">{failureCategories.map((item) => <div className="suite-card" key={item.category}><div className="suite-info"><strong>{item.category.replace(/_/g, " ")}</strong><span>{item.affected_cases} affected test case(s)</span></div><strong>{item.failure_count} failures</strong></div>)}</div>}
            </section>
            <section className="panel"><PanelTitle title="Target environment quality" subtitle="Execution and failure rates grouped by target hostname" />
              {targetHosts.length === 0 ? <Empty title="No target history yet" text="Target host quality appears after executions are recorded." /> : <div className="suite-list">{targetHosts.map((item) => <div className="suite-card" key={item.host}><div className="suite-info"><strong>{item.host}</strong><span>{item.runs} runs · {item.failed_runs} runs with failures · {item.failed_checks} failed checks</span></div><strong>{item.pass_rate}% pass</strong></div>)}</div>}
            </section>
            <section className="panel"><PanelTitle title="HTTP response distribution" subtitle="Observed response codes across recorded test results" />
              {statusCodes.length === 0 ? <Empty title="No response data yet" text="Response codes will appear after test runs are saved." /> : <div className="suite-list">{statusCodes.map((item) => <div className="suite-card" key={item.label}><div className="suite-info"><strong>HTTP {item.label}</strong><span>{item.failed_count} failed result(s)</span></div><strong>{item.result_count} · {item.share_percent}%</strong></div>)}</div>}
            </section>
            <section className="panel"><PanelTitle title="Slowest test cases" subtitle="Average execution time across saved results (minimum two samples)" />
              {slowCases.length === 0 ? <Empty title="Not enough timing data" text="A case appears after at least two saved results." /> : <div className="suite-list">{slowCases.map((item) => <div className="suite-card" key={item.case_id}><div className="suite-info"><strong>{item.case_name}</strong><span>{item.sample_count} samples · max {item.maximum_duration_ms}ms</span></div><strong>{Math.round(item.average_duration_ms)}ms avg</strong></div>)}</div>}
            </section>
            <section className="panel"><PanelTitle title="Flaky test cases" subtitle="Cases that have both passed and failed in recent history" />
              {flakyCases.length === 0 ? <Empty title="No flaky cases detected" text="A case is flagged after it has both passed and failed." /> : <div className="suite-list">{flakyCases.map((item) => <div className="suite-card" key={item.case_id}><div className="suite-info"><strong>{item.case_name}</strong><span>{item.passed} passed · {item.failed} failed across {item.runs_observed} results</span></div><strong>{item.flaky_rate}%</strong></div>)}</div>}
            </section>
            <section className="panel"><PanelTitle title="Most frequent failures" subtitle="Cases with the highest historical failure counts" />
              {failureHotspots.length === 0 ? <Empty title="No recurring failures" text="Failed cases will appear here when runs record failures." /> : <div className="suite-list">{failureHotspots.map((item) => <div className="suite-card" key={item.case_id}><div className="suite-info"><strong>{item.case_name}</strong><span>{item.failure_count} failures across {item.affected_runs} run(s)</span></div><strong>{new Date(item.last_failed_at).toLocaleDateString()}</strong></div>)}</div>}
            </section>
            <section className="panel"><PanelTitle title="Daily execution trend" subtitle="Run volume and pass rate over the last 14 days" />
              <div className="trend-list">{runTrend.map((item) => <div className="trend-row" key={item.date}><span>{new Date(item.date + "T00:00:00").toLocaleDateString(undefined, { month: "short", day: "numeric" })}</span><div className="trend-track"><i style={{ width: `${Math.min(item.runs * 12, 100)}%` }} /></div><strong>{item.runs} runs</strong><small>{item.pass_rate}% pass</small></div>)}</div>
            </section>
            <section className="panel"><PanelTitle title="Suite quality breakdown" subtitle="Pass rates and execution volume by test suite" />
              {suiteAnalytics.length === 0 ? <Empty title="No suite metrics yet" text="Create suites and record executions to compare quality." /> : <div className="suite-list">{suiteAnalytics.map((item) => <div className="suite-card" key={item.suite_id}><div className="suite-info"><strong>{item.suite_name}</strong><span>{item.total_cases} cases · {item.total_runs} runs · {item.passed_checks} passed · {item.failed_checks} failed</span></div><strong>{Math.round(item.pass_rate)}%</strong></div>)}</div>}
            </section>
            <div className="content-grid">
              <section className="panel"><PanelTitle title="Quick execution" subtitle="Run a suite against an authorized target." />
                <div className="field"><label>TEST SUITE</label><select value={selectedSuite} onChange={(e) => setSelectedSuite(e.target.value ? Number(e.target.value) : "")}><option value="">Select a suite</option>{suites.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></div>
                <div className="field"><label>TARGET BASE URL</label><input value={targetUrl} onChange={(e) => setTargetUrl(e.target.value)} placeholder="https://your-staging-site.com" /></div>
                <div className="run-summary"><span>{selectedCases.length} test cases selected</span><span>Browser: Chromium</span></div>
                <button className="primary-btn full" disabled={busy || !apiHealthy} onClick={runSuite}>{busy ? "Executing…" : "▶  Run selected suite"}</button>
                <p className="helper">Only test websites and environments you are authorized to access.</p>
              </section>
              <section className="panel"><PanelTitle title="Recent activity" subtitle="Latest test executions" />
                {runs.length === 0 ? <Empty title="No test runs yet" text="Your suite executions will appear here." /> : <div className="activity-list">{runs.slice(0, 5).map((run) => <RunRow key={run.id} run={run} />)}</div>}
              </section>
            </div>
            <section className="panel"><PanelTitle title="Test suites" subtitle="Your configured test collections" action={<button className="text-btn" onClick={() => setTab("suites")}>Manage suites →</button>} />
              {suites.length === 0 ? <Empty title="No suites created" text="Create your first suite to start organizing checks." /> : <SuiteList suites={suites} onSelect={(id) => { setSelectedSuite(id); setTab("cases"); }} />}
            </section>
          </>}

          {tab === "suites" && <div className="content-grid">
            <section className="panel"><PanelTitle title="Create a test suite" subtitle="Group related checks together." />
              <form onSubmit={createSuite}><div className="field"><label>SUITE NAME</label><input value={suiteName} onChange={(e) => setSuiteName(e.target.value)} placeholder="e.g. Checkout flow" required minLength={2} /></div><div className="field"><label>DESCRIPTION</label><textarea value={suiteDescription} onChange={(e) => setSuiteDescription(e.target.value)} placeholder="What does this suite validate?" rows={4} /></div><button className="primary-btn" disabled={busy}>Create suite</button></form>
            </section>
            <section className="panel"><PanelTitle title="All test suites" subtitle={`${suites.length} suite(s) configured`} action={<label className="import-btn">↑ Import suite backup<input type="file" accept=".json,application/json" onChange={importSuiteJson} disabled={busy} /></label>} />
              <input className="suite-search" aria-label="Search suites" placeholder="Search suite name or description…" value={suiteSearch} onChange={(e) => setSuiteSearch(e.target.value)} />
              {suites.length === 0 ? <Empty title="Nothing here yet" text="Create a suite using the form." /> : suites.filter((suite) => `${suite.name} ${suite.description}`.toLowerCase().includes(suiteSearch.trim().toLowerCase())).length === 0 ? <Empty title="No matching suites" text="Try another search term." /> : <div className="suite-list">{suites.filter((suite) => `${suite.name} ${suite.description}`.toLowerCase().includes(suiteSearch.trim().toLowerCase())).map((suite) => <div className="suite-card suite-card-editable" key={suite.id}><div className="suite-symbol">▤</div>{editingSuiteId === suite.id ? <form className="suite-edit-form" onSubmit={saveSuiteEdit}><input aria-label="Suite name" value={editSuiteName} onChange={(e) => setEditSuiteName(e.target.value)} required minLength={2} /><textarea aria-label="Suite description" value={editSuiteDescription} onChange={(e) => setEditSuiteDescription(e.target.value)} rows={2} /><div className="suite-edit-actions"><button className="small-btn" type="submit" disabled={busy}>Save</button><button className="small-btn muted" type="button" onClick={() => setEditingSuiteId(null)}>Cancel</button></div></form> : <><div className="suite-info"><strong>{suite.name}</strong><span>{suite.description || "No description"} · {suite.case_count} cases</span></div><a className="export-btn" href={api.exportSuiteUrl(suite.id)}>↓ JSON</a><button className="small-btn" onClick={() => startSuiteEdit(suite)}>Edit</button><button className="small-btn" onClick={() => void perform(() => api.duplicateSuite(suite.id), "Suite duplicated with its test cases.")}>Duplicate</button><button className="small-btn" onClick={() => { setSelectedSuite(suite.id); setTab("cases"); }}>Open</button><button className="icon-btn danger" title="Delete suite" onClick={() => { if (confirm("Delete this suite and its cases/runs?")) void perform(() => api.deleteSuite(suite.id), "Suite deleted."); }}>×</button></>}</div>)}</div>}
            </section>
          </div>}

          {tab === "cases" && <div className="content-grid">
            <section className="panel"><PanelTitle title="Add a test case" subtitle="Define an HTTP response smoke check." />
              <form onSubmit={createCase}><div className="field"><label>TEST SUITE</label><select value={selectedSuite} onChange={(e) => setSelectedSuite(e.target.value ? Number(e.target.value) : "")} required><option value="">Select suite</option>{suites.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></div><div className="field"><label>CASE NAME</label><input value={caseName} onChange={(e) => setCaseName(e.target.value)} placeholder="Homepage returns successfully" required minLength={2} /></div><div className="field"><label>DESCRIPTION</label><textarea value={caseDescription} onChange={(e) => setCaseDescription(e.target.value)} rows={3} placeholder="Describe what is being checked" /></div><div className="field"><label>URL PATH</label><input value={casePath} onChange={(e) => setCasePath(e.target.value)} placeholder="/" required /></div><div className="field"><label>EXPECTED HTTP STATUS</label><input type="number" min={100} max={599} value={expectedStatus} onChange={(e) => setExpectedStatus(Number(e.target.value))} /></div><button className="primary-btn" disabled={busy || !selectedSuite}>Add test case</button></form>
            </section>
            <section className="panel"><PanelTitle title="Test cases" subtitle={selectedSuite ? `${visibleCases.length} of ${selectedCases.length} case(s) shown` : "Select a suite to view cases"} action={<div className="case-panel-actions">{selectedSuite && <><a className="export-btn" href={api.suiteReadinessUrl(Number(selectedSuite))} target="_blank" rel="noreferrer">Suite readiness</a><a className="export-btn" href={api.playwrightExportUrl(Number(selectedSuite))}>Export Playwright spec</a></>}<a className="export-btn" href={`${import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"}/api/v1/cases/export/csv${selectedSuite ? `?suite_id=${selectedSuite}` : ""}`}>↓ Export CSV</a>{selectedCaseIds.length > 0 && <><button className="bulk-delete-btn" onClick={deleteSelectedCases} disabled={busy}>Delete selected ({selectedCaseIds.length})</button><button className="small-btn" onClick={() => { if (!selectedSuite || selectedCaseIds.length === 0) return; void perform(() => api.executeSelected(Number(selectedSuite), selectedCaseIds, targetUrl), "Selected test cases executed."); setTab("runs"); }} disabled={busy || !selectedSuite}>Run selected</button></>}<label className="import-btn">↑ Import JSON<input type="file" accept=".json,application/json" onChange={importCases} disabled={busy} /></label><label className="import-btn">↑ Import CSV<input type="file" accept=".csv,text/csv" onChange={importCasesCsv} disabled={busy} /></label></div>} />
              {selectedCases.length > 0 && <div className="case-filters"><input aria-label="Search test cases" placeholder="Search name, description, or path…" value={caseSearch} onChange={(e) => setCaseSearch(e.target.value)} /><select aria-label="Filter by expected status" value={caseStatusFilter} onChange={(e) => setCaseStatusFilter(e.target.value)}><option value="all">All expected statuses</option><option value="200">HTTP 200</option><option value="201">HTTP 201</option><option value="204">HTTP 204</option><option value="301">HTTP 301</option><option value="400">HTTP 400</option><option value="401">HTTP 401</option><option value="403">HTTP 403</option><option value="404">HTTP 404</option><option value="500">HTTP 500</option></select></div>}
              {selectedCases.length === 0 ? <Empty title="No test cases" text="Add a case to the selected suite." /> : visibleCases.length === 0 ? <Empty title="No matching cases" text="Change the search term or expected status filter." /> : <div className="case-list">{visibleCases.map((item) => <div className="case-row case-row-editable" key={item.id}><label className="case-select"><input type="checkbox" aria-label={`Select ${item.name}`} checked={selectedCaseIds.includes(item.id)} onChange={(e) => toggleCaseSelection(item.id, e.target.checked)} /><span>✓</span></label>{editingCaseId === item.id ? <form className="case-edit-form" onSubmit={saveCaseEdit}><input aria-label="Case name" value={editCaseName} onChange={(e) => setEditCaseName(e.target.value)} required minLength={2} /><input aria-label="Case description" value={editCaseDescription} onChange={(e) => setEditCaseDescription(e.target.value)} placeholder="Description" /><div className="case-edit-fields"><input aria-label="Target path" value={editCasePath} onChange={(e) => setEditCasePath(e.target.value)} required /><input aria-label="Expected HTTP status" type="number" min={100} max={599} value={editExpectedStatus} onChange={(e) => setEditExpectedStatus(Number(e.target.value))} /></div><div className="case-edit-actions"><button className="small-btn" type="submit" disabled={busy}>Save</button><button className="small-btn muted" type="button" onClick={() => setEditingCaseId(null)}>Cancel</button></div></form> : <><div className="case-info"><strong>{item.name}</strong><span>{item.target_path} · expects HTTP {item.expected_status}</span></div><button className="small-btn" onClick={() => startCaseEdit(item)}>Edit</button><button className="small-btn" onClick={() => void perform(async () => { const history = await api.caseHistory(item.id); setCaseHistory((current) => ({...current, [item.id]: history})); }, "Case execution history loaded.")}>History</button><a className="export-btn" href={api.caseHistoryCsvUrl(item.id)}>Export history</a><button className="small-btn" disabled={busy} onClick={() => void perform(() => api.duplicateCase(item.id), "Test case duplicated.")}>Duplicate</button>{caseHistory[item.id] && <div className="case-history">{caseHistory[item.id].length === 0 ? <small>No saved executions for this case.</small> : caseHistory[item.id].map((entry) => <div key={entry.run_id}><strong>Run #{entry.run_id}</strong><span>{entry.status} · {entry.duration_ms}ms · {entry.target_url}</span><small>{new Date(entry.started_at).toLocaleString()}</small></div>)}</div>}<button className="icon-btn danger" title="Delete case" onClick={() => void perform(() => api.deleteCase(item.id), "Test case deleted.")}>×</button></>}</div>)}</div>}
            </section>
          </div>}

          {tab === "runs" && <section className="panel"><PanelTitle title="Execution history" subtitle={`${visibleRuns.length} of ${runs.length} recorded run(s)`} />
            <div className="result-search-toolbar"><input aria-label="Search result case name" placeholder="Find case results by name…" value={resultCaseSearch} onChange={(e) => setResultCaseSearch(e.target.value)} /><select aria-label="Filter result status" value={resultStatus} onChange={(e) => setResultStatus(e.target.value)}><option value="">All case outcomes</option><option value="failed">Failed</option><option value="passed">Passed</option></select><button className="small-btn" disabled={busy} onClick={() => void perform(async () => setResultMatches(await api.searchResults(resultStatus, resultCaseSearch)), "Result search completed.")}>Search results</button><a className="export-btn" href={api.resultsCsvUrl(resultStatus, resultCaseSearch)}>Export CSV</a></div>
            {resultMatches.length > 0 && <div className="result-search-list">{resultMatches.map((item) => <div key={`${item.run_id}-${item.case_id}`}><strong>Run #{item.run_id} · {item.case_name}</strong><span>{item.status} · expected {item.expected_status}, actual {item.actual_status ?? "N/A"} · {item.duration_ms}ms · {item.target_url}</span>{item.error_message && <small>{item.error_message}</small>}</div>)}</div>}
            <div className="run-compare-toolbar"><input aria-label="First run ID" type="number" min="1" placeholder="First run ID" value={compareFirst} onChange={(e) => setCompareFirst(e.target.value)} /><input aria-label="Second run ID" type="number" min="1" placeholder="Second run ID" value={compareSecond} onChange={(e) => setCompareSecond(e.target.value)} /><button className="small-btn" disabled={busy || !compareFirst || !compareSecond} onClick={() => void perform(async () => { const result = await api.compareRuns(Number(compareFirst), Number(compareSecond)); setRunComparison(result); }, "Run comparison loaded.")}>Compare runs</button></div>
            {runComparison && <div className="run-comparison"><strong>Comparison: #{runComparison.first_run_id} vs #{runComparison.second_run_id}</strong>{runComparison.cases.length === 0 ? <p>No case results are available in these runs.</p> : runComparison.cases.map((item) => <div className="result-line" key={item.case_id}><strong>{item.case_name}</strong><span>{item.first_status} → {item.second_status}</span><span>{item.first_duration_ms ?? "—"}ms → {item.second_duration_ms ?? "—"}ms</span>{item.status_changed && <em>Status changed</em>}</div>)}<button className="small-btn muted" onClick={() => setRunComparison(null)}>Close comparison</button></div>}
            <div className="run-toolbar"><div className="run-filters"><input aria-label="Search target URL" placeholder="Search target URL…" value={runTargetSearch} onChange={(e) => setRunTargetSearch(e.target.value)} /><select aria-label="Filter runs by suite" value={runSuiteFilter} onChange={(e) => setRunSuiteFilter(e.target.value)}><option value="all">All suites</option>{suites.map((suite) => <option key={suite.id} value={suite.id}>{suite.name}</option>)}</select><select aria-label="Filter runs by result" value={runStatusFilter} onChange={(e) => setRunStatusFilter(e.target.value)}><option value="all">All results</option><option value="completed">Completed</option><option value="failed">Has failures</option></select><input aria-label="Runs from date" type="date" value={runDateFrom} onChange={(e) => setRunDateFrom(e.target.value)} /><input aria-label="Runs through date" type="date" value={runDateTo} min={runDateFrom || undefined} onChange={(e) => setRunDateTo(e.target.value)} /></div><div className="run-actions">{selectedRunIds.length > 0 && <button className="bulk-delete-btn" disabled={busy} onClick={deleteSelectedRuns}>Delete selected ({selectedRunIds.length})</button>}<a className="export-btn" href={`${import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"}/api/v1/runs/export/csv`}>↓ Export CSV</a></div></div>
            {runs.length === 0 ? <Empty title="No executions recorded" text="Run a test suite from the overview to see results." /> : visibleRuns.length === 0 ? <Empty title="No matching runs" text="Change the suite or result filter." /> : <div className="runs-table"><div className="table-head"><span>RUN</span><span>SUITE</span><span>RESULT</span><span>TARGET</span><span>DATE</span></div>{visibleRuns.map((run) => <div className="table-row" key={run.id}><label className="run-select"><input type="checkbox" aria-label={`Select run ${run.id}`} checked={selectedRunIds.includes(run.id)} onChange={(e) => toggleRunSelection(run.id, e.target.checked)} /></label><strong>#{run.id}</strong><span>{suites.find((s) => s.id === run.suite_id)?.name || `Suite ${run.suite_id}`}</span><span><Status status={run.status} /> <small>{run.passed}/{run.total} passed</small></span><span className="target-cell">{run.target_url}</span><span>{new Date(run.started_at).toLocaleString()}</span><a className="export-btn" href={api.runJsonUrl(run.id)}>JSON report</a><button className="small-btn" disabled={busy} onClick={() => void perform(() => api.rerun(run.id), `Run #${run.id} re-executed.`)}>Re-run</button>{run.failed > 0 && <button className="small-btn" disabled={busy} onClick={() => void perform(() => api.rerunFailed(run.id), `Failed cases from run #${run.id} retried.`)}>Retry failed</button>}<button className="small-btn" disabled={busy} onClick={() => { if (confirm(`Delete run #${run.id} and its saved results?`)) void perform(() => api.deleteRun(run.id), `Run #${run.id} deleted.`); }}>Delete</button><div className="run-details">{run.results.map((result) => <div key={result.id} className="result-line"><Status status={result.status} /><strong>{result.case_name}</strong><span>Expected {result.expected_status} · Actual {result.actual_status ?? "N/A"} · {result.duration_ms}ms</span>{result.error_message && <em>{result.error_message}</em>}</div>)}</div></div>)}</div>}{hasMoreRuns && <button className="small-btn load-more-btn" disabled={loadingMoreRuns} onClick={() => void loadMoreRuns()}>{loadingMoreRuns ? "Loading…" : "Load more runs"}</button>}
          </section>}
          {tab === "quality" && <QualityGatesPanel />}
          {tab === "risk" && <CaseRiskPanel />}
          {tab === "budgets" && <DurationBudgetPanel />}
          <footer>TestPilot QA Platform <span>Built for reliable software quality · MVP</span></footer>
        </section>
      </main>
    </div>
  );
}

function Stat({ label, value, detail, icon }: { label: string; value: number; detail: string; icon: string }) {
  return <div className="stat-card"><div className="stat-top"><span>{label}</span><i>{icon}</i></div><strong>{value.toString().padStart(2, "0")}</strong><small>{detail}</small></div>;
}
function PanelTitle({ title, subtitle, action }: { title: string; subtitle: string; action?: ReactNode }) {
  return <div className="panel-title"><div><h2>{title}</h2><p>{subtitle}</p></div>{action}</div>;
}
function Empty({ title, text }: { title: string; text: string }) {
  return <div className="empty-state"><div>◇</div><strong>{title}</strong><span>{text}</span></div>;
}
function Status({ status }: { status: string }) {
  const good = status === "passed" || status === "completed";
  return <span className={`status ${good ? "good" : "bad"}`}><i />{status.replace(/_/g, " ")}</span>;
}
function RunRow({ run }: { run: TestRun }) {
  return <div className="activity-row"><div className="activity-icon">◷</div><div><strong>Run #{run.id}</strong><span>{run.total} checks · {run.target_url}</span></div><Status status={run.status} /></div>;
}
function SuiteList({ suites, onSelect }: { suites: Suite[]; onSelect: (id: number) => void }) {
  return <div className="suite-list">{suites.slice(0, 6).map((suite) => <button className="suite-card clickable" key={suite.id} onClick={() => onSelect(suite.id)}><div className="suite-symbol">▤</div><div className="suite-info"><strong>{suite.name}</strong><span>{suite.case_count} test cases · {suite.description || "No description"}</span></div><span className="arrow">→</span></button>)}</div>;
}
