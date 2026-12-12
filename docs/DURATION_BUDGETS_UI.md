# Suite duration budget dashboard

The Duration budgets workspace calls `GET /api/v1/analytics/duration-budgets`.
Reviewers can change the millisecond budget and the number of recent completed
runs sampled per active suite.

Each suite displays P50, P95, maximum duration, overrun count, and overrun rate.
A suite with no measurements is clearly shown as NO DATA and is not treated as
meeting the budget. Inputs are bounded by the API policy and the panel surfaces validation errors without changing saved test data.
