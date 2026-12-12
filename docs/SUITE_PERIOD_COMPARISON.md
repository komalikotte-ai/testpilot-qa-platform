# Suite period comparison

`GET /api/v1/analytics/suite-period-comparison` compares suite check pass rates
across two adjacent, equal-length windows. `period_days` is 1–90 (default 14).

The response includes run/check totals and pass rates for both periods, the
change in percentage points, and a trend classification:
- improving: gain greater than one percentage point;
- regressing: loss greater than one percentage point;
- stable: change within one percentage point;
- new baseline: current data exists but the previous window does not;
- no current data: no checks were recorded in the latest window.

Only active suites and non-running executions are considered. This comparison
is descriptive; low sample sizes should be reviewed before drawing conclusions.
