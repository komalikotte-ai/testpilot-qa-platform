# Test case risk prioritization

The risk endpoint helps QA teams decide which test cases deserve attention first.
It combines three explainable signals: observed failure frequency, the case's
declared priority, and how long it has been since the case was last executed.

## Endpoint

`GET /api/v1/analytics/case-risk`

| Parameter | Default | Bounds |
| --- | ---: | ---: |
| `samples` | 10 | 1–100 recent completed results per case |
| `stale_after_days` | 30 | 1–365 days |
| `limit` | 100 | 1–500 returned cases |
| `suite_id` | omitted | Optional positive suite identifier |

The score is explainable and capped at 100:
- Failure contribution: 50% of the observed failure percentage.
- Priority contribution: critical 25, high 18, normal 10, low 5.
- Freshness contribution: up to 25 points, reaching its maximum at the stale threshold.
- Cases that have never been executed receive the maximum freshness contribution.

Risk bands are high (70+), medium (40–69.99), and low (below 40). The response
includes each component's source values, the risk score, and the most recent
failure message where applicable. Archived suites are excluded.
