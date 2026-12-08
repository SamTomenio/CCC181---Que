# Demo plan: 7-minute presentation (web app and API)

| Time | Part | What I will show |
| --- | --- | --- |
| 1 min | Problem | Loading-bay queue at a plant in Iligan City; Ramon (driver) cannot see his place or bay, Liza (dispatcher) calls trucks by radio; MVP is join, see place, call and serve |
| 2 min | User flow | On a phone-width screen: join with plate and vehicle type, see "You are number X of Y", then staff calls with a bay and time, and serves |
| 1 min | Data | ERD, a row in psql (`SELECT ... FROM tickets`), Reports page (daily summary, today by service, load by vehicle type) |
| 2 min | API | Run the Postman collection (all tests pass), then send one request that must fail: `PATCH` a served ticket to `called` returns 409 |
| 1 min | Code | `call_next` in `queries.py`: `FOR UPDATE SKIP LOCKED` so two staff never get the same truck |

## Failure plan

- Before my turn: Docker Desktop running, `docker compose up -d` healthy, venv active, `flask --app app run` started, at least two waiting tickets.
- If the network or app fails: walk through `docs/week6/report.md` screenshots and the code, or play a 2 to 3 minute screen recording.

## Practised answers (say them in my own words)

- **Data: why these tables and keys? What happens on delete?** companies, trucks, services and tickets so truck details live once and each visit is a ticket. Foreign keys are ON DELETE RESTRICT, so a service or truck with tickets cannot be deleted. Drivers soft-delete (`driver_deleted`), staff hard-delete.
- **Queries: walk me through the join. Where is the index used?** (explain `WAITING_LIST`; point to the `EXPLAIN ANALYZE` plans in `performance.md`)
- **Concurrency: two users at the same moment?** Call next locks the row with `FOR UPDATE SKIP LOCKED`; joining twice with the same truck is blocked by `uq_one_open_ticket_per_truck`.
- **API design: why this status code? Why PATCH and not PUT?** 201 with Location on create, 422 for bad values, 409 when the change contradicts the current state. PATCH changes one field; PUT would replace the whole ticket.
- **Validation: what stops bad data if someone skips the form?** The API validates every field on the server, and the database has CHECK, NOT NULL, UNIQUE and FK constraints.
- **Process: show the issue, branch and pull request.** Issue (Week 6), branch `feature/week6-api`, PR into `main`, tag `week6`.