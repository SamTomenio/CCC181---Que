# Week 6 report: DockQ queries and REST API

## 1. Title details

| Item | Details |
| --- | --- |
| App | DockQ |
| Setting | Truck loading and unloading queue, Iligan City |
| Student | Sam B. Tomenio |
| Student ID | 2024-1845 |
| Section | CS3A |
| Report date | December 9, 2026 |
| Issue | [Week 6: queries, reports and REST API (#10)](https://github.com/SamTomenio/CCC181---Que/issues/10) |
| Pull request | **Pending:** create the PR from `feature/week6-api` into `main`, then add its link here. |

DockQ helps truck drivers wait away from the loading-bay gate while keeping
their place in line visible. Dispatchers can monitor services, call trucks to
a bay, and review queue activity.

## 2. Plan

The plan covers the staff queue join, per-service ticket position, daily and
service reports, long-wait identification, a vehicle-type report for
dispatcher Liza, and the versioned API. The reports support Liza's need to
understand demand and average waits by service and vehicle type.

- [Week 6 plan](plan.md)
- [API reference](../api.md)
- [Requirements](../requirements.md)

The plan's requirement mappings should be checked against the requirements
table before submission. In particular, the staff waiting-list query relates
to FR-05; FR-04 is the driver's ability to leave the queue.

## 3. Queries

The SQL and implementation notes are also in [queries.md](queries.md). Screenshots
below show the corresponding results in DockQ.

### Staff queue join

This query joins the active tickets to trucks and services and optionally
includes company information. The service filter is a bound parameter.

```sql
SELECT t.id AS number,
       tr.plate,
       tr.vehicle_type,
       t.driver_name AS driver,
       c.name AS company,
       s.name AS service,
       t.service_id,
       t.status,
       t.bay,
       t.arrive_by,
       t.created_at,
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

**Requirement:** FR-05, staff can view and filter the waiting list.

![DockQ staff dashboard](screenshots/Staff-Dashboard.png)

The queue join is implemented by `waiting_list()` in `queries.py`. The
before-and-after `SELECT` statement count and the database-to-dashboard
row-count comparison have **not yet been recorded**; add those results to
[queries.md](queries.md).

### Position in line

The window function numbers waiting tickets independently for each service.
The ticket ID provides a stable tie-breaker when creation times match.

```sql
WITH line AS (
    SELECT id,
           ROW_NUMBER() OVER (
               PARTITION BY service_id ORDER BY created_at, id
           ) AS position,
           COUNT(*) OVER (PARTITION BY service_id) AS in_line
    FROM tickets
    WHERE status = 'waiting'
)
SELECT position, in_line
FROM line
WHERE id = :ticket_id;
```

**Requirement:** FR-02, drivers can see their ticket position and how many
trucks are ahead.

![DockQ My place page](screenshots/myplace.png)

The position was checked with three tickets: the third ticket changed from
3 of 3 to 2 of 2 after the first was served.

### Daily summary

This report groups ticket records by the date in Manila and uses aggregate
filters for the current ticket statuses.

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

**Requirement:** FR-07 supports staff tracking ticket outcomes. FR-12 is not
fully met: the current model uses `left` for both a driver's departure and a
staff no-show, and this summary is not broken down by service.

### Today by service

The date predicate is in the `LEFT JOIN` condition so a service with no
tickets today still appears.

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

**Requirement:** staff operational report supporting FR-07; this is also a
custom report from the Week 6 plan.

### Waiting longer than average

The staff queue uses a scalar subquery to compare a waiting ticket's age with
the average time from creation to call.

```sql
t.created_at < now() - (
    SELECT AVG(called_at - created_at)
    FROM tickets
    WHERE called_at IS NOT NULL
) AS waiting_long
```

**Requirement:** FR-05, helping staff identify tickets that need attention
while monitoring the queue.

![Waiting-long badge on the staff dashboard](screenshots/Staff-Dashboard.png)

The badge appears only when the comparison is true. Before any ticket has a
`called_at` value, the average is `NULL` and no ticket is flagged.

### Dispatcher report by vehicle type

This report groups historical tickets by vehicle type and calculates ticket
count, served count, and average time from joining to being called.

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

**Requirement:** FR-14, vehicle types are stored and visible to staff; this
report is Liza's custom demand-by-vehicle report.

![DockQ reports page](screenshots/reports.png)

## 4. Correctness: expected versus actual

The required five-ticket hand-check has **not yet been run**, so actual values
and match results are intentionally left pending rather than estimated. Run
the scenario below in a clean development dataset, then fill in the actual
column and confirm the numbers match:

1. Create four tickets for Loading and one for Unloading today.
2. Serve two of the five tickets and mark one as left.
3. Ensure no other tickets were created today, or account for them separately.
4. Open `/staff/reports` and record the displayed values.

| Query | Expected (by hand) | Actual | Match? |
| --- | --- | --- | --- |
| Daily summary for the test date | joined 5, served 2, left 1, served 40.0% | **Pending test** | **Pending** |
| Today by service | Loading 4, Unloading 1, Clean 0 (if Clean is an active service) | **Pending test** | **Pending** |

## 5. Concurrency

DockQ's race condition is two dispatchers calling next for the same service
at nearly the same time. Without a lock, both could select the same oldest
waiting truck. `call_next()` selects with `FOR UPDATE SKIP LOCKED`, updates
the selected ticket, and commits the transaction. A second request skips a
ticket currently locked by the first request.

The recorded two-connection PostgreSQL check used isolated test rows: one
connection locked ticket 101 and the other selected ticket 102 using
`SKIP LOCKED`. Both transactions were rolled back afterward. The check is
described in [concurrency.md](concurrency.md).

The written evidence still needs to record the plain `FOR UPDATE` comparison
requested by the assignment: show the second connection waiting on the lock,
then repeat with `SKIP LOCKED` and show it selecting a different ticket
without waiting. The row-lock test is not proof of two simultaneous Flask
requests.

## 6. Performance

The benchmark in [performance.md](performance.md) measured the same ordered
waiting-ticket lookup on a temporary 200,000-row fixture. In that run, the
sequential scan took **9.130 ms**. With the partial waiting index, the bitmap
index/heap scan and sort took **4.841 ms**, about 47% lower execution time.
The measured plan still sorts by `created_at, id`; the index does not include
the ID tie-breaker.

**Before**

```text
Sort  (cost=5131.56..5156.43 rows=9948 width=16) (actual time=8.515..8.814 rows=10000 loops=1)
  Sort Key: created_at, id
  Sort Method: quicksort  Memory: 697kB
  Buffers: local read=1471
  ->  Seq Scan on dockq_perf_tickets  (cost=0.00..4471.00 rows=9948 width=16) (actual time=0.007..7.775 rows=10000 loops=1)
        Filter: ((service_id = 2) AND (status = 'waiting'::text))
        Rows Removed by Filter: 190000
        Buffers: local read=1471
Planning:
  Buffers: shared hit=15
Planning Time: 0.049 ms
Execution Time: 9.130 ms
```

**After**

```text
Sort  (cost=2466.71..2490.24 rows=9413 width=16) (actual time=4.263..4.516 rows=10000 loops=1)
  Sort Key: created_at, id
  Sort Method: quicksort  Memory: 697kB
  Buffers: local read=1511
  ->  Bitmap Heap Scan on dockq_perf_tickets  (cost=233.24..1845.43 rows=9413 width=16) (actual time=0.409..3.573 rows=10000 loops=1)
        Recheck Cond: ((service_id = 2) AND (status = 'waiting'::text))
        Heap Blocks: exact=1471
        Buffers: local read=1511
        ->  Bitmap Index Scan on dockq_perf_ix_waiting  (cost=0.00..230.88 rows=9413 width=0) (actual time=0.292..0.292 rows=10000 loops=1)
              Index Cond: (service_id = 2)
              Buffers: local read=40
Planning:
  Buffers: shared hit=22, local read=1
Planning Time: 0.240 ms
Execution Time: 4.841 ms
```

The recorded `EXPLAIN ANALYZE` output is in [performance.md](performance.md).
Important limitation: the measurement used a temporary table and temporary
index, not the app's `tickets` table with migration index
`ix_tickets_waiting`. Repeat the assigned before/after test against the
development database and update that evidence before treating this checkpoint
as complete.

## 7. API

All endpoints are under `/api/v1`. See [api.md](../api.md) for parameters,
request bodies, response examples, and error formats.

| Method and path | Purpose | Success | Example error |
| --- | --- | --- | --- |
| `GET /services` | List active services | 200 | 404 wrong path |
| `GET /tickets` | Filter and page tickets | 200 | 400 invalid status |
| `POST /tickets` | Join a service queue | 201 + `Location` | 422 invalid fields |
| `GET /tickets/{id}` | Read ticket and position | 200 | 404 |
| `PATCH /tickets/{id}` | Change ticket status | 200 | 409 invalid transition |
| `DELETE /tickets/{id}` | Delete ticket | 204 | 404 |
| `POST /services/{id}/call-next` | Call next waiting ticket | 200 | 409 empty queue |
| `GET /trucks` | List trucks | 200 | 400 invalid vehicle type |
| `GET /trucks/{id}` | Read a truck | 200 | 404 |
| `PATCH /trucks/{id}` | Change truck vehicle type | 200 | 422 invalid vehicle type |

The Postman Collection Runner evidence is included in the next section.
Individual API success/error response screenshots are **pending capture**.

## 8. Tests

The Postman Collection Runner screenshot records **52 assertions passed,
0 failed, 0 skipped, and 0 errors** across 27 requests. This verifies the
collection's functional checks in that run; it is not a concurrency or
performance benchmark.

![Postman Collection Runner results](screenshots/collection-runner.png)

The report page and API list routes also returned HTTP 200 in the local
Flask test client. The invalid ticket-status query returned HTTP 400 with a
JSON error. API response screenshots are still pending as noted above.

## 9. Reflection

The Postman part was the hardest, especially adapting the collection to the
Local Mode v3 YAML format and keeping the requests in an order where later
requests could use the IDs created earlier.

Before the Flutter app relies on the API, I would add authentication and
authorization for staff-only operations. The current development API and
staff pages do not require staff login.

## 10. Declaration

Copilot AI assistant: used to review requirements, test API workflows, and
help draft documentation; I reviewed and verified the work.
