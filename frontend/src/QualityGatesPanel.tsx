import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import type { QualityGateReport } from "./types";

export default function QualityGatesPanel() {
  const [minimumRuns, setMinimumRuns] = useState(3);
  const [maximumFailureRate, setMaximumFailureRate] = useState(0);
  const [recentRuns, setRecentRuns] = useState(10);
  const [report, setReport] = useState<QualityGateReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const evaluate = useCallback(async () => {
    setLoading(true);
    setError("");
    try { setReport(await api.qualityGates(minimumRuns, maximumFailureRate, recentRuns)); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to evaluate quality gates."); }
    finally { setLoading(false); }
  }, [minimumRuns, maximumFailureRate, recentRuns]);

  useEffect(() => { void evaluate(); }, [evaluate]);

  return <div className="quality-gates-page">
    <section className="panel">
      <div className="panel-title"><div><h2>Release quality policy</h2><p>Evaluate recent completed runs for every active test suite.</p></div><button className="primary-btn" onClick={() => void evaluate()} disabled={loading}>{loading ? "Evaluating…" : "Evaluate policy"}</button></div>
      <div className="quality-policy-fields">
        <label>Minimum completed runs<input type="number" min="1" max="100" value={minimumRuns} onChange={(event) => setMinimumRuns(Number(event.target.value))} /></label>
        <label>Maximum failed-check rate (%)<input type="number" min="0" max="100" step="0.1" value={maximumFailureRate} onChange={(event) => setMaximumFailureRate(Number(event.target.value))} /></label>
        <label>Recent runs per suite<input type="number" min="1" max="100" value={recentRuns} onChange={(event) => setRecentRuns(Number(event.target.value))} /></label>
      </div>
      {error && <div className="alert error" role="alert">{error}</div>}
    </section>
    {report && <>
      <section className="stats-grid quality-summary">
        <div className="stat-card"><div className="stat-top">ACTIVE SUITES</div><strong>{report.summary.total_suites}</strong><small>Included in this evaluation</small></div>
        <div className="stat-card"><div className="stat-top">PASSING</div><strong>{report.summary.passing_suites}</strong><small>Meet the configured policy</small></div>
        <div className="stat-card"><div className="stat-top">FAILING</div><strong>{report.summary.failing_suites}</strong><small>Need investigation or more history</small></div>
        <div className="stat-card"><div className="stat-top">RELEASE DECISION</div><strong>{report.summary.passed ? "PASS" : "HOLD"}</strong><small>{report.summary.passed ? "All active suites passed" : "At least one gate did not pass"}</small></div>
      </section>
      <section className="panel">
        <div className="panel-title"><div><h2>Suite-by-suite evaluation</h2><p>Failure rate is calculated from check totals, not run counts.</p></div><span className={report.summary.passed ? "quality-decision pass" : "quality-decision hold"}>{report.summary.passed ? "READY" : "HOLD"}</span></div>
        {report.suites.length === 0 ? <div className="empty-state"><strong>No active suites</strong><span>Create a suite before evaluating release readiness.</span></div> : <div className="quality-suite-list">
          {report.suites.map((suite) => <article className="quality-suite" key={suite.suite_id}>
            <div className="quality-suite-heading"><div><strong>{suite.suite_name}</strong><small>{suite.sample_runs} of {suite.required_runs} required runs · {suite.total_checks} checks</small></div><span className={suite.passed ? "quality-decision pass" : "quality-decision hold"}>{suite.passed ? "PASS" : "FAIL"}</span></div>
            <div className="quality-metrics"><span>{suite.passed_checks} passed</span><span>{suite.failed_checks} failed</span><span>{suite.failure_rate_percent}% failure rate</span><span>Limit {suite.maximum_failure_rate_percent}%</span></div>
            {suite.reasons.length > 0 && <ul className="quality-reasons">{suite.reasons.map((reason) => <li key={reason}>{reason.replace(/_/g, " ")}</li>)}</ul>}
          </article>)}
        </div>}
        <p className="quality-timestamp">Evaluated {new Date(report.evaluated_at).toLocaleString()}</p>
      </section>
    </>}
  </div>;
}
