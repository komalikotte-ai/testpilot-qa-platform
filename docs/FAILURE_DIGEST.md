# Recurring failure digest

`GET /api/v1/analytics/failure-digest` groups repeated failed-result messages
inside a configurable lookback window.

- `days`: lookback window from 1 to 365 days.
- `minimum_occurrences`: minimum matching failed results.
- `limit`: maximum fingerprints returned.

Normalization replaces URLs, UUID-like identifiers, and numeric values before
hashing, allowing recurring failures with changing request IDs or record
numbers to be grouped. Each item reports affected cases/runs and first/last
observed timestamps. The report is read-only and does not modify test results.
