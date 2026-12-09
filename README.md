# DockQ: Truck Loading and Unloading Queue

DockQ helps truck drivers waiting to load or unload in Iligan City. Drivers
join the queue from a phone and see their place; dispatchers call trucks to a
bay, manage service queues, and review reports. PostgreSQL stores the queue
data, and a versioned JSON API makes it available to other clients.

## Who it is for

| Person | Persona | What they do |
| --- | --- | --- |
| Driver | Ramon | Joins a queue, sees position/status and call details, and leaves or archives a ticket |
| Dispatcher | Liza | Monitors queues, calls and serves trucks, manages services, and reviews reports |

## Features

- Join the Loading or Unloading queue with driver, truck, company, and service details.
- See a live ticket status and position; the page refreshes status every 10 seconds.
- Call the next truck or selected trucks with a bay and arrival time.
- Serve, mark no-show/left, and archive tickets.
- Manage services and review daily, service, and vehicle-type reports.
- Use a JSON API for services, tickets, call-next, and trucks.
- Use database joins, window functions, reports, row locks, and indexes.

## Documentation

- [Requirements](docs/requirements.md)
- [REST API reference](docs/api.md)
- [Week 6 plan](docs/week6/plan.md)
- [Week 6 query evidence](docs/week6/queries.md)
- [Week 6 report](docs/week6/report.md)
- [Call-next concurrency evidence](docs/week6/concurrency.md)
- [Waiting-queue index performance](docs/week6/performance.md)

## Run locally

Requirements: Python 3.11 or newer and Docker Desktop.

1. Create a local `.env` file (it is ignored by Git) with `POSTGRES_PASSWORD`,
   `DATABASE_URL`, and `SECRET_KEY`. Use the same password in `POSTGRES_PASSWORD`
   and in the database URL. Do not commit this file.
2. Install Python dependencies and start PostgreSQL:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   docker compose up -d
   ```

3. Apply migrations, seed the initial services, and run Flask:

   ```powershell
   flask --app app db upgrade
   flask --app app seed
   flask --app app run --debug
   ```

Open `http://127.0.0.1:5000`. The database is exposed on local port `5433`.
Stop Flask with `Ctrl+C`; stop the database with `docker compose down`.

## Main pages and API

| Path | Purpose |
| --- | --- |
| `/` | Home page |
| `/join` | Join a service queue |
| `/queue/{id}` | My place and live ticket status |
| `/staff` | Staff dashboard and queue actions |
| `/staff/reports` | Daily, service, and vehicle-type reports |
| `/staff/services` | Manage services |
| `/api/v1/...` | JSON API; see the [API reference](docs/api.md) |

Staff pages do not require login in this course version. Do not expose this
development app publicly.

## Verify the queue workflow

1. Join three tickets for the same service using three different truck plates.
2. Open the third ticket's My place page and note its position.
3. From `/staff`, serve the first waiting ticket. The third ticket's position
   should update on its next refresh (within 10 seconds).
4. To check **Waiting long**, use data that has at least one called ticket with
   a recorded wait and a waiting ticket older than that average. The dashboard
   shows the badge only when the comparison is true.
5. To check concurrent **Call next**, ensure at least two tickets are waiting
   for one service, then send two `POST /api/v1/services/{id}/call-next`
   requests at nearly the same time. The successful responses should contain
   different ticket IDs. See the [API reference](docs/api.md) for request
   details.

## Project layout

```text
app.py                 Flask web routes
api.py                 REST API blueprint
models.py              SQLAlchemy models and indexes
queries.py             Queue, report, and concurrency queries
migrations/            Database migrations
templates/             Jinja pages
static/                CSS and JavaScript
docs/                  Requirements and project documentation
```

Built for CCC181. The current development version uses Flask, SQLAlchemy,
PostgreSQL, and Bootstrap.
