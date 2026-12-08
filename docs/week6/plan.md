# Week 6 plan: queries and API

> Requirement IDs below are my best mapping from `docs/requirements.md`. Check each against your file and fix any that differ.

## 1a. Questions the app asks

| Question | Who asks | Requirement | Kind of query |
| --- | --- | --- | --- |
| Which trucks are waiting or called, with plate, vehicle type, driver and service? | Staff (Liza, dispatcher) | FR-04 | JOIN of three tables, plus a LEFT JOIN for the optional company |
| What number am I, out of how many in line for my service? | Driver (Ramon) | FR-02 | Window function (`ROW_NUMBER`, `COUNT OVER`) |
| How many trucks joined, were served or left each day? | Staff | FR-07 | Aggregate with `FILTER`, in a CTE |
| Which services had trucks today, including services with none? | Staff | FR-07 | LEFT JOIN with GROUP BY |
| Which waiting trucks have waited longer than the average wait? | Staff | FR-04 | Scalar subquery |
| How busy and how slow is each vehicle type? (Liza suggested vehicle type) | Staff (Liza) | FR-14 | GROUP BY with HAVING |
| Who gets called when two staff press Call next at once? | Staff | FR-06 | Transaction with `FOR UPDATE SKIP LOCKED` |

## 1b. API endpoints

| Method and path | Purpose | Success | Errors | Requirement |
| --- | --- | --- | --- | --- |
| `GET /api/v1/services` | List active services | 200 | | FR-11 |
| `GET /api/v1/tickets?status=waiting` | List tickets, filtered and paged | 200 | 400 | FR-04 |
| `POST /api/v1/tickets` | Join the queue | 201 | 400, 409, 422 | FR-01 |
| `GET /api/v1/tickets/{id}` | One ticket with its position | 200 | 404 | FR-02 |
| `PATCH /api/v1/tickets/{id}` | Change status (call with bay, serve, leave) | 200 | 404, 409, 422 | FR-03, FR-07 |
| `DELETE /api/v1/tickets/{id}` | Remove a mistaken ticket | 204 | 404 | FR-06 |
| `POST /api/v1/services/{id}/call-next` | Call the oldest waiting truck for a service | 200 | 404, 409 | FR-06 |
| `GET /api/v1/trucks?vehicle_type=` | List trucks (my own resource) | 200 | 400 | FR-14 |
| `GET /api/v1/trucks/{id}` | One truck | 200 | 404 | FR-14 |
| `PATCH /api/v1/trucks/{id}` | Correct a truck's vehicle type | 200 | 400, 404, 422 | FR-14 |