# Suite execution duration budgets

The analytics API compares recent suite execution time with a caller-supplied
budget. CI pipelines can use this signal to detect suites that are consuming
too much of a build window.

## Endpoint

`GET /api/v1/analytics/duration-budgets`

| Parameter | Default | Bounds |
| --- | ---: | ---: |
| `budget_ms` | 30000 | 1–600000 |
| `runs_per_suite` | 20 | 1–100 |

A run duration is the sum of its persisted test-result durations. Only recent
non-running runs are sampled. The response includes median (P50), nearest-rank
P95, maximum duration, budget overrun count and rate, and a per-suite decision.

Suites with no completed samples are reported as not within budget. Missing
measurements are not evidence that a suite is fast. Archived suites are omitted
from the active reporting set.
