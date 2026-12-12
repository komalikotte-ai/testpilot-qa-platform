export interface Suite {
  id: number;
  name: string;
  description: string;
  created_at: string;
  case_count: number;
  labels: string[];
}
export interface TestCase {
  id: number;
  suite_id: number;
  name: string;
  description: string;
  target_path: string;
  expected_status: number;
  priority: "critical" | "high" | "normal" | "low";
  tags: string[];
  created_at: string;
}
export interface Result {
  id: number;
  case_id: number;
  case_name: string;
  status: string;
  actual_status: number | null;
  expected_status: number;
  duration_ms: number;
  error_message: string;
}
export interface TestRun {
  id: number;
  suite_id: number;
  target_url: string;
  status: string;
  total: number;
  passed: number;
  failed: number;
  started_at: string;
  results: Result[];
}


export interface DashboardSummary {
  total_suites: number;
  total_cases: number;
  total_runs: number;
  passed_checks: number;
  failed_checks: number;
  pass_rate: number;
}


export interface SuiteAnalytics {
  suite_id: number;
  suite_name: string;
  total_cases: number;
  total_runs: number;
  passed_checks: number;
  failed_checks: number;
  pass_rate: number;
}


export interface RunComparisonCase {
  case_id: number;
  case_name: string;
  first_status: string;
  second_status: string;
  first_duration_ms: number | null;
  second_duration_ms: number | null;
  status_changed: boolean;
}
export interface RunComparison {
  first_run_id: number;
  second_run_id: number;
  cases: RunComparisonCase[];
}


export interface RunTrendPoint {
  date: string;
  runs: number;
  passed_checks: number;
  failed_checks: number;
  pass_rate: number;
}


export interface SearchResult { run_id:number; suite_id:number; target_url:string; started_at:string; case_id:number; case_name:string; status:string; expected_status:number; actual_status:number|null; duration_ms:number; error_message:string; }


export interface FailureHotspot { case_id:number; case_name:string; failure_count:number; affected_runs:number; last_failed_at:string; }


export interface FlakyCase { case_id:number; case_name:string; passed:number; failed:number; latest_run_at:string; runs_observed:number; flaky_rate:number; }


export interface SlowCase { case_id:number; case_name:string; sample_count:number; average_duration_ms:number; maximum_duration_ms:number; }


export interface StatusCodeMetric { actual_status:number|null; label:string; result_count:number; failed_count:number; share_percent:number; }


export interface TargetHostMetric { host:string; runs:number; passed_checks:number; failed_checks:number; failed_runs:number; pass_rate:number; failed_run_rate:number; }


export interface FailureCategoryMetric { category:string; failure_count:number; affected_cases:number; latest_failure_at:string; }


export interface SuiteStabilityMetric { suite_id:number; suite_name:string; runs_observed:number; stable_runs:number; unstable_runs:number; stability_rate:number; }


export interface CoverageGap { case_id:number; suite_id:number; suite_name:string; case_name:string; target_path:string; }

export interface RegressionMetric { case_id:number; case_name:string; previous_run_at:string; latest_run_at:string; latest_error:string; }

export interface CaseDurationTrend { case_id:number; case_name:string; sample_count:number; latest_duration_ms:number; average_duration_ms:number; minimum_duration_ms:number; maximum_duration_ms:number; duration_change_ms:number; }

export interface ExecutionCalendarDay { date:string; runs:number; passed:number; failed:number; pass_rate:number; }

export interface StatusMismatch { run_id:number; suite_id:number; case_id:number; case_name:string; expected_status:number; actual_status:number|null; started_at:string; error_message:string; }

export interface SuiteComparisonSummary { suite_id:number; suite_name:string; case_count:number; run_count:number; passed_checks:number; failed_checks:number; pass_rate:number; }
export interface SuiteComparison { first:SuiteComparisonSummary; second:SuiteComparisonSummary; pass_rate_difference:number; }

export interface SlowExecution { run_id:number; suite_id:number; case_id:number; case_name:string; duration_ms:number; status:string; started_at:string; threshold_ms:number; }

export interface RecentFailures { total:number; limit:number; offset:number; items:SearchResult[]; }

export interface EndpointReliability { target_path:string; checks:number; passed:number; failed:number; pass_rate:number; }

export interface RunIntegrity { run_id:number; stored_total:number; actual_total:number; stored_passed:number; actual_passed:number; stored_failed:number; actual_failed:number; integrity_ok:boolean; issues:string[]; }

export interface CaseExecutionFrequency { case_id:number; suite_id:number; case_name:string; target_path:string; execution_count:number; last_executed_at:string|null; never_executed:boolean; }


export interface FlakyConfidence {
  case_id: number;
  case_name: string;
  runs_observed: number;
  passed: number;
  failed: number;
  flaky_rate: number;
  confidence_level: number;
  lower_bound: number;
  upper_bound: number;
}


export interface DetailedRunComparisonCase { case_id: number; case_name: string; category: "regressed" | "recovered" | "unchanged" | "newly_included" | "removed"; previous_status: string | null; current_status: string | null; duration_delta_ms: number | null; }
export interface DetailedRunComparison { first_run_id: number; second_run_id: number; summary: Record<DetailedRunComparisonCase["category"], number>; cases: DetailedRunComparisonCase[]; }


export interface RetryAttempt {
  id: number;
  run_id: number;
  case_id: number;
  attempt_number: number;
  status: string;
  actual_status: number | null;
  duration_ms: number;
  error_message: string;
  created_at: string;
}
export interface RetryExecution {
  run: TestRun;
  max_attempts: number;
  attempts: Array<Omit<RetryAttempt, "id" | "run_id" | "created_at"> & { case_name: string }>;
}

export interface QualityGateSuite {
  suite_id: number;
  suite_name: string;
  passed: boolean;
  sample_runs: number;
  required_runs: number;
  recent_runs_limit: number;
  passed_checks: number;
  failed_checks: number;
  total_checks: number;
  failure_rate_percent: number;
  maximum_failure_rate_percent: number;
  reasons: string[];
}
export interface QualityGateReport {
  evaluated_at: string;
  policy: {
    minimum_completed_runs: number;
    maximum_failure_rate_percent: number;
    recent_runs_per_suite: number;
  };
  summary: {
    total_suites: number;
    passing_suites: number;
    failing_suites: number;
    passed: boolean;
  };
  suites: QualityGateSuite[];
}

export interface CaseRiskItem {
  case_id: number;
  suite_id: number;
  suite_name: string;
  case_name: string;
  priority: "critical" | "high" | "normal" | "low";
  risk_score: number;
  risk_band: "high" | "medium" | "low";
  sample_runs: number;
  failed_runs: number;
  failure_rate_percent: number;
  last_executed_at: string | null;
  days_since_last_execution: number | null;
  never_executed: boolean;
  latest_error: string;
}
export interface CaseRiskReport {
  policy: { samples_per_case: number; stale_after_days: number };
  summary: { total_cases: number; returned_cases: number; high_risk: number; medium_risk: number; low_risk: number; never_executed: number };
  items: CaseRiskItem[];
}
 
export interface DurationBudgetSuite {
  suite_id: number;
  suite_name: string;
  sample_runs: number;
  budget_ms: number;
  p50_duration_ms: number | null;
  p95_duration_ms: number | null;
  maximum_duration_ms: number | null;
  budget_overruns: number;
  budget_overrun_rate_percent: number;
  within_budget: boolean;
}
export interface DurationBudgetReport {
  policy: { budget_ms: number; runs_per_suite: number };
  summary: { total_suites: number; suites_with_samples: number; within_budget: number; over_budget: number };
  suites: DurationBudgetSuite[];
}
