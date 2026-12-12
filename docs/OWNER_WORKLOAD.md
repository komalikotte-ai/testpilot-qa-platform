# Test case owner workload

`GET /api/v1/analytics/owner-workload` summarizes assigned active test cases
by owner. It reports assigned and never-executed cases, cases with failures
inside a configurable recent window, and total failed results in that window.

Parameters:
- `days`: failure lookback window, 1–365 days (default 30).
- `suite_id`: optional positive suite identifier.

Owners are ranked by recent failure burden, then assigned case count. This is a
workload signal for planning and review; it should not be used as an individual
performance score.
