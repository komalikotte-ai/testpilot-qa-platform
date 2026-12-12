# Test run retention preview

`GET /api/v1/operations/retention-preview` estimates how much historical test
run data is older than a chosen retention window.

The endpoint accepts `older_than_days` (30–3650, default 90) and reports
eligible completed runs and their saved results, grouped by suite. Active
running executions are excluded.

This is a read-only preview. It never deletes, archives, or modifies data.
Use the counts to plan a separate reviewed retention operation; do not infer
storage savings from row counts alone.
