from flask import Blueprint, current_app, request, url_for
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from models import Company, Service, Ticket, Truck, db
from queries import call_next, queue_position

import re

api = Blueprint("api", __name__, url_prefix="/api/v1")

PLATE_RE = re.compile(r"^[A-Z0-9 -]{4,12}$")
VEHICLE_TYPES = ["4-wheeler", "6-wheeler", "8-wheeler",
                 "10-wheeler", "trailer", "other"]
STATUSES = {"waiting", "called", "served", "left"}
# Allowed status changes (a small state machine). Anything else is 409.
NEXT = {"waiting": {"called", "left"},
        "called": {"served", "left", "waiting"}}


def problem(status, title, errors=None):
    """Every API error has the same shape: {"title": ..., "status": ..., "errors": {...}}."""
    body = {"title": title, "status": status}
    if errors:
        body["errors"] = errors
    return body, status


@api.errorhandler(HTTPException)
def http_error(e):
    return problem(e.code, e.name)


@api.app_errorhandler(404)
@api.app_errorhandler(405)
def routing_error(e):
    # A wrong URL or method never reaches the blueprint, so catch it app-wide
    # and answer in JSON only for API paths. Other pages keep Flask's HTML page.
    if request.path.startswith(api.url_prefix):
        return problem(e.code, e.name)
    return e


@api.errorhandler(Exception)
def server_error(e):
    db.session.rollback()
    current_app.logger.exception(e)
    return problem(500, "Something went wrong.")


# ---------- serializers: decide exactly which fields leave the server ----------
def service_json(s):
    return {"id": s.id, "name": s.name, "avg_minutes": s.avg_minutes}


def truck_json(tr):
    return {"id": tr.id, "plate": tr.plate, "vehicle_type": tr.vehicle_type,
            "company": tr.company.name if tr.company else None}


def ticket_json(t):
    position, in_line = queue_position(t.id)
    return {
        "id": t.id,
        "status": t.status,
        "driver_name": t.driver_name,
        "truck_id": t.truck_id,
        "plate": t.truck.plate,
        "vehicle_type": t.truck.vehicle_type,
        "service_id": t.service_id,
        "service": t.service.name,
        "bay": t.bay,
        "arrive_by": t.arrive_by.strftime("%H:%M") if t.arrive_by else None,
        "position": position,
        "in_line": in_line,
        "created_at": t.created_at.isoformat(),
        "called_at": t.called_at.isoformat() if t.called_at else None,
    }


# ---------- read ----------
@api.get("/services")
def list_services():
    stmt = select(Service).filter_by(active=True).order_by(Service.name)
    return [service_json(s) for s in db.session.scalars(stmt)]


@api.get("/tickets")
def list_tickets():
    status = request.args.get("status", "waiting")
    if status not in STATUSES:
        return problem(400, f"Unknown status '{status}'.")
    limit = min(max(request.args.get("limit", 20, type=int), 1), 100)
    offset = max(request.args.get("offset", 0, type=int), 0)
    base = select(Ticket).filter_by(status=status)
    service_id = request.args.get("service_id", type=int)
    if service_id:
        base = base.filter_by(service_id=service_id)
    total = db.session.scalar(select(func.count()).select_from(base.subquery()))
    items = db.session.scalars(
        base.order_by(Ticket.created_at, Ticket.id).limit(limit).offset(offset)).all()
    return {"items": [ticket_json(t) for t in items],
            "total": total, "limit": limit, "offset": offset}


@api.get("/tickets/<int:ticket_id>")
def get_ticket(ticket_id):
    return ticket_json(db.get_or_404(Ticket, ticket_id))


# ---------- create ----------
def validate_ticket(data):
    errors = {}
    name = data.get("driver_name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
        errors["driver_name"] = "Required, up to 80 characters."
    plate = data.get("plate")
    if not isinstance(plate, str) or not PLATE_RE.match(plate.strip().upper()):
        errors["plate"] = "4-12 characters: capital letters, numbers, space or dash."
    vt = data.get("vehicle_type", "other")
    if vt not in VEHICLE_TYPES:
        errors["vehicle_type"] = f"Must be one of {VEHICLE_TYPES}."
    company = data.get("company")
    if company is not None and (not isinstance(company, str) or len(company.strip()) > 120):
        errors["company"] = "Text, up to 120 characters."
    sid = data.get("service_id")
    if not isinstance(sid, int) or isinstance(sid, bool):
        errors["service_id"] = "Required integer."
    else:
        s = db.session.get(Service, sid)
        if s is None or not s.active:
            errors["service_id"] = "No such service."
    return errors


@api.post("/tickets")
def create_ticket():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")
    errors = validate_ticket(data)
    if errors:
        return problem(422, "Invalid ticket.", errors)

    plate = data["plate"].strip().upper()
    company = None
    if data.get("company") and data["company"].strip():
        cname = data["company"].strip()
        company = db.session.scalar(select(Company).where(Company.name == cname))
        if company is None:
            company = Company(name=cname)
            db.session.add(company)
            db.session.flush()
    truck = db.session.scalar(select(Truck).where(Truck.plate == plate))
    if truck is None:
        truck = Truck(plate=plate, vehicle_type=data.get("vehicle_type", "other"),
                      company_id=company.id if company else None)
        db.session.add(truck)
        db.session.flush()
    t = Ticket(driver_name=data["driver_name"].strip(), truck_id=truck.id,
               service_id=data["service_id"])
    db.session.add(t)
    try:
        db.session.commit()
    except IntegrityError:
        # uq_one_open_ticket_per_truck: this truck is already waiting or called
        db.session.rollback()
        return problem(409, f"Truck {plate} is already in the queue.")
    return ticket_json(t), 201, {"Location": url_for("api.get_ticket", ticket_id=t.id)}


# ---------- change ----------
@api.patch("/tickets/<int:ticket_id>")
def update_ticket(ticket_id):
    t = db.get_or_404(Ticket, ticket_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "status" not in data:
        return problem(422, "Invalid change.", {"status": "Required."})
    new = data["status"]
    if new not in STATUSES:
        return problem(422, "Invalid change.",
                       {"status": f"Must be one of {sorted(STATUSES)}."})
    if new not in NEXT.get(t.status, set()):
        return problem(409, f"Cannot go from {t.status} to {new}.")
    t.status = new
    if new == "called":
        t.called_at = func.now()
        bay = data.get("bay")
        if isinstance(bay, str) and bay.strip():
            t.bay = bay.strip()[:20]
    if new in ("served", "left"):
        t.closed_at = func.now()
    db.session.commit()
    return ticket_json(t)


# ---------- delete and call next ----------
@api.delete("/tickets/<int:ticket_id>")
def delete_ticket(ticket_id):
    db.session.delete(db.get_or_404(Ticket, ticket_id))
    db.session.commit()
    return "", 204


@api.post("/services/<int:service_id>/call-next")
def api_call_next(service_id):
    db.get_or_404(Service, service_id)
    data = request.get_json(silent=True) or {}
    bay = data.get("bay") if isinstance(data, dict) else None
    t = call_next(service_id, bay.strip()[:20] if isinstance(bay, str) else None)
    if t is None:
        return problem(409, "No one is waiting for this service.")
    return ticket_json(t)


# ---------- your setting's own resource: trucks ----------
@api.get("/trucks")
def list_trucks():
    vt = request.args.get("vehicle_type")
    if vt is not None and vt not in VEHICLE_TYPES:
        return problem(400, f"Unknown vehicle_type '{vt}'.")
    limit = min(max(request.args.get("limit", 20, type=int), 1), 100)
    offset = max(request.args.get("offset", 0, type=int), 0)
    base = select(Truck)
    if vt:
        base = base.filter_by(vehicle_type=vt)
    total = db.session.scalar(select(func.count()).select_from(base.subquery()))
    items = db.session.scalars(
        base.order_by(Truck.plate, Truck.id).limit(limit).offset(offset)).all()
    return {"items": [truck_json(tr) for tr in items],
            "total": total, "limit": limit, "offset": offset}


@api.get("/trucks/<int:truck_id>")
def get_truck(truck_id):
    return truck_json(db.get_or_404(Truck, truck_id))


@api.patch("/trucks/<int:truck_id>")
def update_truck(truck_id):
    tr = db.get_or_404(Truck, truck_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")
    vt = data.get("vehicle_type")
    if vt not in VEHICLE_TYPES:
        return problem(422, "Invalid truck.",
                       {"vehicle_type": f"Must be one of {VEHICLE_TYPES}."})
    tr.vehicle_type = vt
    db.session.commit()
    return truck_json(tr)