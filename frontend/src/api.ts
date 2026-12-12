import type { CaseExecutionFrequency, RunIntegrity, EndpointReliability, RecentFailures, SlowExecution, SuiteComparison, StatusMismatch, ExecutionCalendarDay, CaseDurationTrend, RegressionMetric, Suite, TestCase, TestRun, DashboardSummary, SuiteAnalytics, RunComparison, RunTrendPoint, SearchResult, FailureHotspot, FlakyCase, SlowCase, StatusCodeMetric, TargetHostMetric, FailureCategoryMetric, SuiteStabilityMetric, CoverageGap, FlakyConfidence, DetailedRunComparison, RetryExecution, RetryAttempt, QualityGateReport, CaseRiskReport, DurationBudgetReport } from "./types";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string }>("/health"),
  dashboardSummary: () => request<DashboardSummary>("/api/v1/analytics/summary"),
  qualityGates: (minimumRuns = 3, maximumFailureRate = 0, recentRuns = 10) => request<QualityGateReport>(`/api/v1/quality-gates/suites?min_runs=${minimumRuns}&max_failure_rate=${maximumFailureRate}&recent_runs=${recentRuns}`),
  caseRisk: (samples = 10, staleDays = 30) => request<CaseRiskReport>(`/api/v1/analytics/case-risk?samples=${samples}&stale_after_days=${staleDays}`),
  durationBudgets: (budgetMs = 30000, runs = 20) => request<DurationBudgetReport>(`/api/v1/analytics/duration-budgets?budget_ms=${budgetMs}&runs_per_suite=${runs}`),
  coverageGaps: () => request<CoverageGap[]>("/api/v1/analytics/coverage-gaps"),
  suiteStability: (runs = 10) => request<SuiteStabilityMetric[]>(`/api/v1/analytics/suite-stability?runs_per_suite=${runs}`),
  failureCategoryAnalytics: () => request<FailureCategoryMetric[]>("/api/v1/analytics/failure-categories"),
  targetHostAnalytics: () => request<TargetHostMetric[]>("/api/v1/analytics/target-hosts"),
  statusCodeDistribution: () => request<StatusCodeMetric[]>("/api/v1/analytics/status-codes"),
  slowestCases: () => request<SlowCase[]>("/api/v1/analytics/slowest-cases"),
  flakyCases: () => request<FlakyCase[]>("/api/v1/analytics/flaky-cases"),
  flakyConfidence: (minimumRuns = 5, limit = 50) => request<FlakyConfidence[]>(`/api/v1/reliability/flaky-confidence?minimum_runs=${minimumRuns}&limit=${limit}`),
  failureHotspots: () => request<FailureHotspot[]>("/api/v1/analytics/failure-hotspots"),
  suiteAnalytics: () => request<SuiteAnalytics[]>("/api/v1/analytics/suites"),
  runTrend: (days = 14) => request<RunTrendPoint[]>(`/api/v1/analytics/trend?days=${days}`),
  suites: (search = "") => request<Suite[]>(`/api/v1/suites${search.trim() ? `?search=${encodeURIComponent(search.trim())}` : ""}`),
  createSuite: (data: { name: string; description: string }) =>
    request<Suite>("/api/v1/suites", { method: "POST", body: JSON.stringify(data) }),
  updateSuite: (id: number, data: { name?: string; description?: string }) =>
    request<Suite>(`/api/v1/suites/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  playwrightExportUrl: (id: number) => `${API}/api/v1/suites/${id}/export/playwright`,
  suiteReadinessUrl: (id: number) => `${API}/api/v1/suites/${id}/readiness`,
  exportSuiteUrl: (id: number) => `${API}/api/v1/suites/${id}/export/json`,
  importSuiteJson: (payload: unknown) => request<Suite>("/api/v1/suites/import/json", { method: "POST", body: JSON.stringify(payload) }),
  duplicateSuite: (id: number) =>
    request<Suite>(`/api/v1/suites/${id}/duplicate`, { method: "POST" }),
  deleteSuite: (id: number) =>
    request<void>(`/api/v1/suites/${id}`, { method: "DELETE" }),
  cases: (suiteId?: number, tag?: string) =>
    request<TestCase[]>(`/api/v1/cases?${new URLSearchParams({ ...(suiteId ? {suite_id:String(suiteId)} : {}), ...(tag ? {tag} : {}) }).toString()}`),
  createCase: (data: { suite_id: number; name: string; description: string; target_path: string; expected_status: number; priority?: "critical" | "high" | "normal" | "low"; tags?: string[] }) =>
    request<TestCase>("/api/v1/cases", { method: "POST", body: JSON.stringify(data) }),
  importCasesCsv: (content: string, suiteId?: number) => request<TestCase[]>(`/api/v1/cases/import-csv${suiteId ? `?suite_id=${suiteId}` : ""}`, { method: "POST", headers: { "Content-Type": "text/csv" }, body: content }),
  bulkCreateCases: (cases: Array<{ suite_id: number; name: string; description?: string; target_path: string; expected_status: number }>) =>
    request<TestCase[]>("/api/v1/cases/bulk", { method: "POST", body: JSON.stringify({ cases }) }),
  caseHistoryCsvUrl: (id: number) => `${API}/api/v1/cases/${id}/history/export/csv`,
  caseHistory: (id: number) => request<Array<{run_id:number;started_at:string;target_url:string;run_status:string;status:string;expected_status:number;actual_status:number|null;duration_ms:number;error_message:string}>>(`/api/v1/cases/${id}/history`),
  duplicateCase: (id: number) => request<TestCase>(`/api/v1/cases/${id}/duplicate`, { method: "POST" }),
  updateCase: (id: number, data: Partial<Pick<TestCase, "name" | "description" | "target_path" | "expected_status" | "priority" | "tags">>) =>
    request<TestCase>(`/api/v1/cases/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  deleteCase: (id: number) =>
    request<void>(`/api/v1/cases/${id}`, { method: "DELETE" }),
  bulkDeleteCases: (ids: number[]) =>
    request<{ deleted_count: number }>("/api/v1/cases/bulk-delete", { method: "POST", body: JSON.stringify({ ids }) }),
  searchResults: (status = "", caseName = "") => request<SearchResult[]>(`/api/v1/runs/results/search?${new URLSearchParams({ ...(status ? {status} : {}), ...(caseName.trim() ? {case_contains:caseName.trim()} : {}) }).toString()}`),
  resultsCsvUrl: (status = "", caseName = "") => `${API}/api/v1/runs/results/export/csv?${new URLSearchParams({ ...(status ? {status} : {}), ...(caseName.trim() ? {case_contains:caseName.trim()} : {}) }).toString()}`,
  compareRuns: (first: number, second: number) => request<RunComparison>(`/api/v1/runs/compare?first_run_id=${first}&second_run_id=${second}`),
  compareRunsDetailed: (first: number, second: number) => request<DetailedRunComparison>(`/api/v1/runs/compare-detailed?first_run_id=${first}&second_run_id=${second}`),
  runs: (limit = 50, offset = 0) => request<TestRun[]>(`/api/v1/runs?limit=${limit}&offset=${offset}`),
  rerun: (runId: number) => request<TestRun>(`/api/v1/runs/${runId}/rerun`, { method: "POST" }),
  rerunFailed: (runId: number) => request<TestRun>(`/api/v1/runs/${runId}/rerun-failed`, { method: "POST" }),
  retryFailedWithAttempts: (runId: number, maxAttempts = 3) => request<RetryExecution>(`/api/v1/runs/${runId}/retry-failed-with-attempts?max_attempts=${maxAttempts}`, { method: "POST" }),
  runAttempts: (runId: number) => request<RetryAttempt[]>(`/api/v1/runs/${runId}/attempts`),
  runJsonUrl: (runId: number) => `${import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"}/api/v1/runs/${runId}/export/json`,
  bulkDeleteRuns: (ids: number[]) => request<{deleted_count:number}>("/api/v1/runs/bulk-delete", { method: "POST", body: JSON.stringify({ids}) }),
  deleteRun: (runId: number) => request<void>(`/api/v1/runs/${runId}`, { method: "DELETE" }),
  executeSelected: (suiteId: number, caseIds: number[], target_url: string) => request<TestRun>(`/api/v1/suites/${suiteId}/runs/selected`, { method: "POST", body: JSON.stringify({ case_ids: caseIds, target_url }) }),
  execute: (suiteId: number, target_url: string) =>
    request<TestRun>(`/api/v1/suites/${suiteId}/runs`, { method: "POST", body: JSON.stringify({ target_url }) }),
  regressions: (limit = 50) => request<RegressionMetric[]>(`/api/v1/analytics/regressions?limit=${limit}`),
  caseDurationTrends: (limit = 20, samples = 10) => request<CaseDurationTrend[]>(`/api/v1/analytics/case-duration-trends?limit=${limit}&samples=${samples}`),
  executionCalendar: (days = 30) => request<ExecutionCalendarDay[]>(`/api/v1/analytics/execution-calendar?days=${days}`),
  statusMismatches: (limit = 100, suiteId?: number) => request<StatusMismatch[]>(`/api/v1/analytics/status-mismatches?${new URLSearchParams({limit:String(limit),...(suiteId?{suite_id:String(suiteId)}:{})})}`),
  compareSuites: (first: number, second: number) => request<SuiteComparison>(`/api/v1/analytics/suite-comparison?first_suite_id=${first}&second_suite_id=${second}`),
  slowExecutions: (thresholdMs = 3000, limit = 50) => request<SlowExecution[]>(`/api/v1/analytics/slow-executions?threshold_ms=${thresholdMs}&limit=${limit}`),
  recentFailures: (limit = 50, offset = 0, suiteId?: number, caseName = "") => request<RecentFailures>(`/api/v1/analytics/recent-failures?${new URLSearchParams({limit:String(limit),offset:String(offset),...(suiteId?{suite_id:String(suiteId)}:{}),...(caseName.trim()?{case_contains:caseName.trim()}:{})})}`),
  endpointReliability: (limit = 50) => request<EndpointReliability[]>(`/api/v1/analytics/endpoint-reliability?limit=${limit}`),
  runIntegrity: (limit = 100) => request<RunIntegrity[]>(`/api/v1/analytics/run-integrity?limit=${limit}`),
  caseExecutionFrequency: (suiteId?: number, limit = 100) => request<CaseExecutionFrequency[]>(`/api/v1/analytics/case-execution-frequency?${new URLSearchParams({limit:String(limit),...(suiteId?{suite_id:String(suiteId)}:{})})}`),
};
