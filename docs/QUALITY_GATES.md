# Automated suite quality gates

TestPilot exposes a policy evaluation endpoint for deciding whether recent suite
execution history is healthy enough to proceed with a release or deployment.

## Endpoint

`GET /api/v1/quality-gates/suites`

| Parameter | Default | Bounds | Meaning |
| --- | ---: | ---: | --- |
| `min_runs` | 3 | 1–100 | Minimum number of completed runs required per active suite |
| `max_failure_rate` | 0 | 0–100 | Maximum allowed failed-check percentage |
| `recent_runs` | 10 | 1–100 | Number of latest completed runs sampled per suite |

The failure rate is calculated from check outcomes, not from the number of runs:

`failed_checks / (passed_checks + failed_checks) * 100`

Only the latest configured number of non-running runs are considered. Archived
suites are excluded because they are not part of the active release surface.

## Response and policy behavior

The response includes the evaluated policy, per-suite sample counts, check totals,
failure rate, and machine-readable reason codes. A suite fails when it has too
few completed runs or its failure rate exceeds the configured threshold.
The overall summary passes only when at least one active suite exists and every
evaluated suite passes.

Example:

```http
GET /api/v1/quality-gates/suites?min_runs=5&max_failure_rate=2&recent_runs=10
```

Use the summary's `passed` value as a release gate. Do not treat a suite with no
history as healthy: insufficient evidence is reported as a failing gate.
