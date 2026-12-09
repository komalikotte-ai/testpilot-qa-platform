# Collection API Pagination

TestPilot collection endpoints use offset-based pagination so the dashboard and
external API clients can load large workspaces without requesting every record
in one response.

## Supported endpoints

| Endpoint | Default limit | Maximum limit | Ordering |
| --- | ---: | ---: | --- |
| `GET /api/v1/suites` | 50 | 100 | Newest suite first |
| `GET /api/v1/cases` | 50 | 100 | Newest case first |
| `GET /api/v1/runs` | 50 | 100 | Newest run first |

The cases endpoint continues to support its existing `suite_id` filter.
Filtering is applied before the limit and offset, so pages contain cases from
the selected suite only.

## Query parameters

- `limit`: number of records to return; defaults to 50 and must be between 1
  and 100.
- `offset`: number of matching records to skip; defaults to 0 and cannot be
  negative.

Example:

```http
GET /api/v1/cases?suite_id=12&limit=20&offset=40
```

This requests the third page of 20 cases for suite 12.

## Compatibility and behavior

Existing clients can continue calling the endpoints without query parameters.
The response remains a JSON array, so this change does not require a frontend
migration. An empty page is returned when the offset is beyond the end of the
collection. Invalid pagination bounds are rejected with HTTP 422 by FastAPI.

Offset pagination is appropriate for the current MVP. If run history grows to
millions of records or records are inserted continuously during browsing, a
future cursor-based API can provide more stable traversal and avoid large
database offsets.
