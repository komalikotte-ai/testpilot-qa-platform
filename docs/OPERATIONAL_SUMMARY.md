# Operational summary snapshot

`GET /api/v1/analytics/operational-summary` combines active inventory and
recent execution health into one bounded dashboard response.

The inventory section reports active suites/cases, cases with at least one
saved result, untested cases, and coverage percentage. The execution section
reports completed run count, pass/fail check totals, pass rate, failed result
count, and latest run timestamp for the requested window.

The `days` parameter is 1–90 (default 7). Archived suites and running
executions are excluded. This endpoint is intended for dashboard loading; use
the detailed analytics endpoints when deeper per-suite or per-case breakdowns
are needed.
