# Waiting-queue index performance

This measurement looks at the ordered waiting-ticket lookup used by DockQ's queue logic. It is based on DockQ's actual partial index from migration `089d03b045e6`, not the different Mito schema in the example.

## Query and index

The benchmark query selects ticket IDs for one service in arrival order, with ticket ID as a deterministic tie-breaker:

```sql
SELECT id
FROM tickets
WHERE service_id = 2 AND status = 'waiting'
ORDER BY created_at, id;
```

DockQ's `ix_tickets_waiting` index is `(service_id, created_at) WHERE status = 'waiting'`. It does **not** include `id`, so the plan can still need a sort for the full `created_at, id` ordering. The benchmark reports the plan as observed; it does not claim an index-only scan.

## Dataset and method

Measured December 9, 2026, with PostgreSQL 17.12 in the local Docker database. To avoid changing application data, the test used a temporary table that disappeared when its connection closed:

- 200,000 synthetic rows across services 1 and 2.
- 20,000 waiting rows total; 10,000 waiting rows for service 2.
- Remaining statuses: 140,000 served, 20,000 called and 20,000 left.
- Synthetic creation timestamps were spaced 38 seconds apart.
- Before the index, the temporary table had only its primary-key index.
- `VACUUM (ANALYZE)` ran before each plan.

The comparison used the same ordered-ID query before and after creating the partial index. No planner settings were forced. This is a single local synthetic-data run, not a full Flask request benchmark or a guarantee of production latency.

The fixture can be recreated in a `psql` session as follows. The temp table is session-local and is removed when the session ends.

```sql
CREATE TEMP TABLE dockq_perf_tickets (
    id bigint PRIMARY KEY,
    service_id integer NOT NULL,
    status text NOT NULL,
    created_at timestamptz NOT NULL
);

INSERT INTO dockq_perf_tickets (id, service_id, status, created_at)
SELECT n,
       CASE WHEN (n / 10) % 2 = 0 THEN 1 ELSE 2 END,
       CASE WHEN n % 10 = 0 THEN 'waiting'
            WHEN n % 10 <= 7 THEN 'served'
            WHEN n % 10 = 8 THEN 'called'
            ELSE 'left' END,
       now() - interval '90 days' + n * interval '38 seconds'
FROM generate_series(1, 200000) AS n;

VACUUM (ANALYZE) dockq_perf_tickets;
```

## Before

Before creating the partial queue index, the query scanned the temporary table and sorted the 10,000 matching rows.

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

## After

The same query ran after adding an index matching DockQ's current migration:

```sql
CREATE INDEX dockq_perf_ix_waiting
ON dockq_perf_tickets (service_id, created_at)
WHERE status = 'waiting';

VACUUM (ANALYZE) dockq_perf_tickets;
```

The plan used the partial index to find matching rows, then read the heap and sorted by `created_at, id`.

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

## Result and limits

In this run, execution time went from 9.130 ms to 4.841 ms (about 1.9 times faster, or 47% lower). Both executions returned 10,000 rows from the same table using the same ordered query. Timings depend on data, cache state, PostgreSQL version and hardware.

The query is an ordered queue lookup, not the complete dashboard query or a contended `call_next` transaction. The Postman screenshot supplied for this project shows 52 API assertions passing; that is functional API evidence, not a performance measurement. The fixture and index above are temporary and do not add or remove any production database rows or indexes.
