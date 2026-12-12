import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import type { CaseRiskReport } from "./types";

export default function CaseRiskPanel() {
  const [samples, setSamples] = useState(10);
  const [staleDays, setStaleDays] = useState(30);
  const [report, setReport] = useState<CaseRiskReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try { setReport(await api.caseRisk(samples, staleDays)); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to load case risk report."); }
    finally { setLoading(false); }
  }, [samples, staleDays]);

  useEffect(() => { void load(); }, [load]);

  return <div className="panel">
    <div className="panel-title"><div><h2>Test case risk register</h2><p>Prioritize cases using recent failures, declared priority, and execution freshness.</p></div><button className="primary-btn" onClick={() => void load()} disabled={loading}>{loading ? "Refreshing…" : "Refresh risk"}</button></div>
    <div className="quality-policy-fields">
      <label>Recent results per case<input type="number" min="1" max="100" value={samples} onChange={(event) => setSamples(Number(event.target.value))} /></label>
      <label>Stale threshold (days)<input type="number" min="1" max="365" value={staleDays} onChange={(event) => setStaleDays(Number(event.target.value))} /></label>
    </div>
    {error && <div className="alert error" role="alert">{error}</div>}
    {report && <>
      <div className="quality-risk-summary">
        <div><strong>{report.summary.total_cases}</strong><span>Tracked cases</span></div>
        <div><strong>{report.summary.high_risk}</strong><span>High risk</span></div>
        <div><strong>{report.summary.medium_risk}</strong><span>Medium risk</span></div>
        <div><strong>{report.summary.never_executed}</strong><span>Never executed</span></div>
      </div>
      {report.items.length === 0 ? <div className="empty-state"><strong>No test cases found</strong><span>Create test cases to populate the risk register.</span></div> : <div className="quality-risk-list">
        {report.items.map((item) => <article key={item.case_id} className="quality-risk-row">
          <div className="quality-risk-title"><div><strong>{item.case_name}</strong><small>{item.suite_name} · {item.priority} priority</small></div><span className={`risk-band ${item.risk_band}`}>{item.risk_band} · {item.risk_score}</span></div>
          <div className="quality-metrics"><span>{item.failure_rate_percent}% failures</span><span>{item.sample_runs} recent samples</span><span>{item.never_executed ? "Never executed" : `Last run ${item.days_since_last_execution}d ago`}</span></div>
          {item.latest_error && <p className="quality-risk-error">{item.latest_error}</p>}
        </article>)}
      </div>}
    </>}
  </div>;
}
