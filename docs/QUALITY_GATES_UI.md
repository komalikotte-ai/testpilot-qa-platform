# Release quality gates dashboard

The frontend includes a Quality gates workspace that calls
`GET /api/v1/quality-gates/suites`. Operators can set the minimum completed
run sample, maximum failed-check percentage, and recent-run window.

The dashboard presents an overall PASS/HOLD decision, counts of passing and
failing active suites, and each suite's check totals, failure rate, sample size,
and machine-readable failure reasons. A suite with insufficient history remains
a failure rather than being silently treated as healthy.

The page refreshes its evaluation when a policy input changes and provides a
manual evaluation action. It does not start test runs or mutate suite data.
