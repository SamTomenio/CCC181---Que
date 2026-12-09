# Week 6 query evidence

These are the PostgreSQL queries used by DockQ's staff queue, ticket-position display, reports, and call-next operation. The implementation is in [queries.py](../../queries.py); the staff report route is in [app.py](../../app.py).

## Staff dashboard queue

The staff dashboard calls `waiting_list(service_id)` once for the queue rows. It joins tickets to trucks and services, and left-joins companies because a truck may not have a company. The optional service filter is a bound parameter. `created_at, id` gives a stable order when two tickets have the same timestamp.

```sql
SELECT t.id AS number,
       tr.plate AS plate,
       tr.vehicle_type AS vehicle_type,
       t.driver_name AS driver,
       c.name AS company,
       s.name AS service,
       t.service_id AS service_id,
       t.status AS status,
       t.bay AS bay,
       t.arrive_by AS arrive_by,
       t.created_at AS created_at,
       COALESCE(
           t.status = 'waiting'
           AND t.created_at < now() - (
               SELECT AVG(called_at - created_at)
               FROM tickets
               WHERE called_at IS NOT NULL
           ), false
       ) AS waiting_long
FROM tickets t
JOIN trucks tr ON tr.id = t.truck_id
JOIN services s ON s.id = t.service_id
LEFT JOIN companies c ON c.id = tr.company_id
WHERE t.status IN ('waiting', 'called')
  AND (CAST(:service_id AS integer) IS NULL OR t.service_id = :service_id)
ORDER BY t.created_at, t.id;
```

The scalar subquery calculates the average time from creation to call over tickets that have a `called_at` value. A waiting ticket older than that average is flagged `waiting_long`. Before any ticket has been called, the average is `NULL` and `COALESCE` makes the flag false.

## Position within a service queue

`queue_position(ticket_id)` ranks only waiting tickets. The `PARTITION BY service_id` keeps each service's line separate; the ID breaks ties in creation time.

```sql
WITH line AS (
    SELECT id,
           ROW_NUMBER() OVER (
               PARTITION BY service_id ORDER BY created_at, id
           ) AS position,
           COUNT(*) OVER (
               PARTITION BY service_id
           ) AS in_line
    FROM tickets
    WHERE status = 'waiting'
)
SELECT position, in_line
FROM line
WHERE id = :ticket_id;
```

Tickets that are not waiting, or do not exist, have no row in this result. The Python helper returns `(None, None)` in that case.

## Daily summary

The report groups tickets by the Manila calendar date on which they were created. It counts all tickets as joined and counts current `served` and `left` statuses separately.

```sql
WITH daily AS (
    SELECT (created_at AT TIME ZONE 'Asia/Manila')::date AS day,
           COUNT(*) AS joined,
           COUNT(*) FILTER (WHERE status = 'served') AS served,
           COUNT(*) FILTER (WHERE status = 'left') AS left_queue
    FROM tickets
    GROUP BY 1
)
SELECT day, joined, served, left_queue,
       ROUND(100.0 * served / joined, 1) AS served_pct
FROM daily
ORDER BY day DESC
LIMIT 7;
```

This returns the latest seven dates that have ticket rows; it does not generate empty dates or filter out older dates before grouping. In DockQ, `left` covers tickets that were left by a driver or marked no-show; the current schema does not distinguish those outcomes.

## Today's tickets by service

This `LEFT JOIN` keeps services with no tickets today. The date condition uses Manila time and is kept in the join condition so empty services remain in the result. Average wait is based on the interval from ticket creation to call.

```sql
SELECT s.name,
       COUNT(t.id) AS tickets,
       AVG(t.called_at - t.created_at) AS avg_wait
FROM services s
LEFT JOIN tickets t
       ON t.service_id = s.id
      AND (t.created_at AT TIME ZONE 'Asia/Manila')::date
          = (now() AT TIME ZONE 'Asia/Manila')::date
GROUP BY s.name
ORDER BY tickets DESC, s.name;
```

## All-time tickets by vehicle type

This report joins tickets to trucks and groups their historical ticket counts by vehicle type. It also counts served tickets and averages the creation-to-call interval for tickets with a `called_at` value. There is no date filter in this query.

```sql
SELECT tr.vehicle_type,
       COUNT(*) AS tickets,
       COUNT(*) FILTER (WHERE t.status = 'served') AS served,
       AVG(t.called_at - t.created_at) AS avg_wait
FROM tickets t
JOIN trucks tr ON tr.id = t.truck_id
GROUP BY tr.vehicle_type
HAVING COUNT(*) > 0
ORDER BY tickets DESC, tr.vehicle_type;
```

## Call next

`call_next(service_id, bay, arrive_by)` is an SQLAlchemy ORM query rather than a SQL string. Its selection is equivalent to:

```sql
SELECT *
FROM tickets
WHERE status = 'waiting'
  AND service_id = :service_id
ORDER BY created_at, id
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

When `service_id` is omitted, the service condition is omitted too. A selected ticket is changed to `called` and committed with the supplied bay and arrival time. The web route supplies both optional values; the API call-next endpoint currently supplies the bay only. See [concurrency.md](concurrency.md) for a two-connection lock check. The query locks a ticket row; DockQ has no station/PC entity to lock.

## Checks

The local Postman collection contains 27 request files and 52 `pm.test` assertions. The supplied Collection Runner screenshot records all 52 passing, with no failures, skips, or errors. That verifies the API requests and expected responses in that run; it is not a concurrency test or a large-data query benchmark.

Read-only Flask test-client checks also returned:

| Request | Result |
| --- | --- |
| `GET /staff` | 200 HTML |
| `GET /staff/reports` | 200 HTML |
| `GET /api/v1/services` | 200 JSON |
| `GET /api/v1/tickets?status=nope` | 400 JSON: `{"status": 400, "title": "Unknown status 'nope'."}` |

The queue index measurement is documented separately in [performance.md](performance.md).