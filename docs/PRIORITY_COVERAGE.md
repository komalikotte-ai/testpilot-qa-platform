# Test coverage by priority

`GET /api/v1/analytics/priority-coverage` summarizes how many active test
cases have at least one saved result, grouped by critical/high/normal/low
priority. It returns tested and untested counts plus coverage percentages.
An optional `suite_id` scopes the report to one suite.

This report uses the presence of a saved result as its coverage definition. It
does not imply that a case is recently exercised or currently passing; use
freshness and reliability reports for those separate questions.
