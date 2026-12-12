import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import type { DurationBudgetReport } from "./types";

export default function DurationBudgetPanel() {
  const [budget, setBudget] = useState(30000);
  const [sample, setSample] = useState(20);
  const [report, setReport] = useState<DurationBudgetReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try { setReport(await api.durationBudgets(budget, sample)); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to load duration budgets."); }
    finally { setLoading(false); }
  }, [budget, sample]);

  useEffect(() => { void load(); }, [load]);

  return <section className="panel">
    <div className="panel-title"><div><h2>Suite execution budgets</h2><p>Compare measured suite durations with a build-time budget.</p></div><button className="primary-btn" onClick={() => void load()} disabled={loading}>{loading ? "Measuring…" : "Recalculate"}</button></div>
    <div className="quality-policy-fields">
      <label>Duration budget (ms)<input type="number" min="1" max="600000" value={budget} onChange={(event) => setBudget(Number(event.target.value))} /></label>
      <label>Recent completed runs<input type="number" min="1" max="100" value={sample} onChange={(event) => setSample(Number(event.target.value))} /></label>
    </div>
    {error && <div className="alert error" role="alert">{error}</div>}
    {report && <>
      <div className="quality-risk-summary">
        <div><strong>{report.summary.total_suites}</strong><span>Active suites</span></div>
        <div><strong>{report.summary.suites_with_samples}</strong><span>With measurements</span></div>
        <div><strong>{report.summary.within_budget}</strong><span>Within budget</span></div>
        <div><strong>{report.summary.over_budget}</strong><span>Over budget</span></div>
      </div>
      {report.suites.length === 0 ? <div className="empty-state"><strong>No active suites</strong><span>Create a suite to track execution time.</span></div> : <div className="quality-suite-list">
        {report.suites.map((suite) => <article className="quality-suite" key={suite.suite_id}>
          <div className="quality-suite-heading"><div><strong>{suite.suite_name}</strong><small>{suite.sample_runs} completed run(s) · budget {suite.budget_ms.toLocaleString()}ms</small></div><span className={suite.within_budget ? "quality-decision pass" : "quality-decision hold"}>{suite.sample_runs ? suite.within_budget ? "WITHIN BUDGET" : "OVER BUDGET" : "NO DATA"}</span></div>
          <div className="quality-metrics"><span>P50 {suite.p50_duration_ms ?? "—"}ms</span><span>P95 {suite.p95_duration_ms ?? "—"}ms</span><span>Max {suite.maximum_duration_ms ?? "—"}ms</span><span>{suite.budget_overruns} overrun(s) · {suite.budget_overrun_rate_percent}%</span></div>
        </article>)}
      </div>}
    </>}
  </section>;
}
