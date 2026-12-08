"""SQL queries for DockQ, written with text() and named parameters (no f-strings)."""
from sqlalchemy import text

from models import Ticket, db

# Part 2 + 4c: staff dashboard in ONE query (3 joins + a subquery for "waiting long")
WAITING_LIST = text("""
    SELECT t.id          AS number,
           tr.plate      AS plate,
           tr.vehicle_type AS vehicle_type,
           t.driver_name AS driver,
           c.name        AS company,
           s.name        AS service,
           t.service_id  AS service_id,
           t.status      AS status,
           t.bay         AS bay,
           t.arrive_by   AS arrive_by,
           t.created_at  AS created_at,
           COALESCE(
               t.status = 'waiting'
               AND t.created_at < now() - (
                   SELECT AVG(called_at - created_at)
                   FROM tickets
                   WHERE called_at IS NOT NULL
               ), false) AS waiting_long
    FROM tickets t
    JOIN trucks tr       ON tr.id = t.truck_id
    JOIN services s      ON s.id = t.service_id
    LEFT JOIN companies c ON c.id = tr.company_id
    WHERE t.status IN ('waiting', 'called')
      AND (CAST(:service_id AS integer) IS NULL OR t.service_id = :service_id)
    ORDER BY t.created_at, t.id
""")


def waiting_list(service_id=None):
    return db.session.execute(WAITING_LIST, {"service_id": service_id}).mappings().all()


# Part 3: window function, position per service
POSITION = text("""
    WITH line AS (
        SELECT id,
               ROW_NUMBER() OVER (PARTITION BY service_id ORDER BY created_at, id) AS position,
               COUNT(*)     OVER (PARTITION BY service_id)                         AS in_line
        FROM tickets
        WHERE status = 'waiting'
    )
    SELECT position, in_line FROM line WHERE id = :ticket_id
""")


def queue_position(ticket_id):
    """Return (position, in_line) for a waiting ticket, or (None, None) if it is not waiting."""
    row = db.session.execute(POSITION, {"ticket_id": ticket_id}).first()
    return (row.position, row.in_line) if row else (None, None)


# Part 4a: daily summary, GROUP BY + FILTER inside a CTE
DAILY_SUMMARY = text("""
    WITH daily AS (
        SELECT (created_at AT TIME ZONE 'Asia/Manila')::date AS day,
               COUNT(*)                                   AS joined,
               COUNT(*) FILTER (WHERE status = 'served')  AS served,
               COUNT(*) FILTER (WHERE status = 'left')    AS left_queue
        FROM tickets
        GROUP BY 1
    )
    SELECT day, joined, served, left_queue,
           ROUND(100.0 * served / joined, 1) AS served_pct
    FROM daily
    ORDER BY day DESC
    LIMIT 7
""")


def daily_summary():
    return db.session.execute(DAILY_SUMMARY).mappings().all()


# Part 4b: today by service, LEFT JOIN keeps services with no tickets
SERVICES_TODAY = text("""
    SELECT s.name,
           COUNT(t.id) AS tickets,
           AVG(t.called_at - t.created_at) AS avg_wait
    FROM services s
    LEFT JOIN tickets t
           ON t.service_id = s.id
          AND (t.created_at AT TIME ZONE 'Asia/Manila')::date
              = (now() AT TIME ZONE 'Asia/Manila')::date
    GROUP BY s.name
    ORDER BY tickets DESC, s.name
""")


def services_today():
    return db.session.execute(SERVICES_TODAY).mappings().all()


# Part 4 "make it yours": the dispatcher (Liza) wants to see load by vehicle type (FR-14)
VEHICLE_REPORT = text("""
    SELECT tr.vehicle_type,
           COUNT(*)                                  AS tickets,
           COUNT(*) FILTER (WHERE t.status = 'served') AS served,
           AVG(t.called_at - t.created_at)           AS avg_wait
    FROM tickets t
    JOIN trucks tr ON tr.id = t.truck_id
    GROUP BY tr.vehicle_type
    HAVING COUNT(*) > 0
    ORDER BY tickets DESC, tr.vehicle_type
""")


def vehicle_report():
    return db.session.execute(VEHICLE_REPORT).mappings().all()


# Part 5: call next, safe against two staff pressing at the same moment
def call_next(service_id=None, bay=None, arrive_by=None):
    """Call the oldest waiting ticket (optionally for one service). Two staff never get the same one."""
    stmt = db.select(Ticket).filter_by(status="waiting")
    if service_id:
        stmt = stmt.filter_by(service_id=service_id)
    stmt = (stmt.order_by(Ticket.created_at, Ticket.id)
            .limit(1)
            .with_for_update(skip_locked=True))
    t = db.session.scalars(stmt).first()
    if t is None:
        return None
    t.status = "called"
    t.called_at = db.func.now()
    t.bay = bay or None
    t.arrive_by = arrive_by
    db.session.commit()
    return t