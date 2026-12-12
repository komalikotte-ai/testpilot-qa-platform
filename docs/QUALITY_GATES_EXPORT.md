# Quality gate CSV export

The quality-gate report supports a CSV download at
`GET /api/v1/quality-gates/suites/export.csv`. It accepts the same policy
parameters as the JSON evaluation endpoint and exports one row per active
suite, including run sample size, check totals, failure rate, pass/fail
decision, and machine-readable reason codes joined with semicolons.

The export is generated from the same evaluation function as the JSON response
so the two formats share identical policy behavior. It is read-only.
