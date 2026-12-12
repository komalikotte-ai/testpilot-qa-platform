# Test case risk dashboard

The Case risk workspace consumes `GET /api/v1/analytics/case-risk`. It lets
reviewers adjust the recent result sample and staleness threshold, then ranks
cases by a transparent score derived from failures, declared priority, and
execution freshness.

The list displays risk band and score, suite and priority, recent failure rate,
sample count, last execution age, and latest failure context. The view is
read-only; it does not change priorities or trigger test execution.
