# Target environment health

`GET /api/v1/analytics/environment-health` ranks target hostnames using recent
completed test runs. The report combines check pass rate (70% of the score) with
a response-time component (30%) based on the nearest-rank P95 duration.

Parameters:
- `runs_per_host`: recent run sample per hostname, 1–100 (default 20).
- `latency_budget_ms`: P95 latency budget, 1–600000 (default 3000).

Health bands are healthy (90+), degraded (70–89.99), and critical (below 70).
The score is a prioritization signal, not a substitute for service-level
monitoring. Hosts with no saved check outcomes receive a zero pass rate.
