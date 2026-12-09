# Call-next concurrency

DockQ's web route and JSON API both use `call_next` in `queries.py`. It selects the oldest waiting ticket for an optional service, ordered by `created_at` and then `id`, and applies PostgreSQL `FOR UPDATE SKIP LOCKED`. If a row is found, the helper marks it `called`, records `called_at` and `bay`, saves `arrive_by` when supplied, then commits. The web route supplies the optional arrival time; the JSON call-next endpoint currently supplies only the bay.

The locked resource is the **ticket row**. DockQ does not assign physical stations or PCs, lock a station row, or set a five-minute deadline. The bay is a text field on the ticket. The web route reports an empty queue with a flash message; the API returns HTTP 409.

## Two-connection check

On December 9, 2026, the PostgreSQL 17.12 database was used to check the row-lock behavior with two independent connections and an isolated, temporary schema. The test table contained two waiting tickets for the same service. Connection A locked the oldest row using plain `FOR UPDATE`; while A held its lock, connection B selected with `SKIP LOCKED`.

```text
Connection A locked the oldest ticket: 101
Connection B with SKIP LOCKED selected: 102
The selected IDs were different: yes
After both transactions rolled back, the oldest ticket was: 101
The oldest ticket was restored: yes
```

The test schema was dropped afterward. No rows in DockQ's `tickets` table were changed. This checks PostgreSQL's row-lock behavior using the same ordered selection pattern as `call_next`; it is not a load test or a simultaneous end-to-end Flask request test.

## Reproduce with two psql sessions

Use a local test database with at least two `waiting` tickets for the same service. Replace `1` below with that service's ID. Do not commit either transaction during this lock-only check.

```sql
-- Connection A
BEGIN;
SELECT id
FROM tickets
WHERE service_id = 1 AND status = 'waiting'
ORDER BY created_at, id
LIMIT 1
FOR UPDATE;
```

While A is still open, run:

```sql
-- Connection B
BEGIN;
SELECT id
FROM tickets
WHERE service_id = 1 AND status = 'waiting'
ORDER BY created_at, id
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

With two available waiting rows, B should return a different ticket without waiting for A. Finish with `ROLLBACK;` in both sessions to release the locks without changing tickets. If only one ticket is waiting, B returns no row.

## API collection result

The supplied Postman Collection Runner screenshot for DockQ reports 52 assertions passed, 0 failed, 0 skipped and 0 errors. Those checks cover the API requests and expected responses in that run; they do not prove simultaneous-call behavior. The two-connection check above is the separate evidence for PostgreSQL `SKIP LOCKED` selection.
