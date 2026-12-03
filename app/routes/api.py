from decimal import Decimal, InvalidOperation
from flask import Blueprint, jsonify, request
from sqlalchemy import or_
from app.extensions import db
from app.models.parking import ParkingSession, ParkingSlot, TariffRule
from app.routes.auth import login_required
from app.services.allocation_service import (
    ParkingError,
    check_in_vehicle,
    check_out_vehicle,
    update_slot_status,
)
from app.services.analytics_service import get_dashboard_summary

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")


@api_bp.errorhandler(ParkingError)
def handle_parking_error(err: ParkingError):
    return jsonify({"error": err.message}), err.status_code


@api_bp.get("/dashboard/summary")
@login_required
def dashboard_summary():
    return jsonify(get_dashboard_summary()), 200


@api_bp.get("/slots")
@login_required
def list_slots():
    zone = request.args.get("zone", "").strip()
    status = request.args.get("status", "").strip().upper()
    v_type = request.args.get("vehicle_type", "").strip().upper()

    query = ParkingSlot.query
    if zone:
        query = query.filter(ParkingSlot.floor_zone == zone)
    if status in {"AVAILABLE", "OCCUPIED", "MAINTENANCE"}:
        query = query.filter(ParkingSlot.status == status)
    if v_type in {"2W", "4W", "EV"}:
        query = query.filter(ParkingSlot.vehicle_type == v_type)

    slots = query.order_by(ParkingSlot.floor_zone.asc(), ParkingSlot.slot_code.asc()).all()
    return jsonify([s.to_dict() for s in slots]), 200


@api_bp.post("/slots")
@login_required
def create_slot():
    data = request.get_json(silent=True) or {}
    slot_code = str(data.get("slot_code", "")).upper().strip()
    floor_zone = str(data.get("floor_zone", "")).strip()
    vehicle_type = str(data.get("vehicle_type", "")).upper().strip()

    if not slot_code or not floor_zone or vehicle_type not in {"2W", "4W", "EV"}:
        return jsonify({"error": "Provide valid slot_code, floor_zone, and vehicle_type (2W/4W/EV)."}), 400

    if ParkingSlot.query.filter_by(slot_code=slot_code).first():
        return jsonify({"error": f"Slot {slot_code} already exists."}), 409

    slot = ParkingSlot(
        slot_code=slot_code,
        floor_zone=floor_zone,
        vehicle_type=vehicle_type,
        status="AVAILABLE",
    )
    db.session.add(slot)
    db.session.commit()
    return jsonify(slot.to_dict()), 201


@api_bp.patch("/slots/<int:slot_id>/status")
@login_required
def patch_slot_status(slot_id: int):
    data = request.get_json(silent=True) or {}
    new_status = str(data.get("status", ""))
    slot = update_slot_status(slot_id, new_status)
    return jsonify(slot.to_dict()), 200


@api_bp.post("/sessions/check-in")
@login_required
def api_check_in():
    data = request.get_json(silent=True) or {}
    vehicle_number = str(data.get("vehicle_number", ""))
    vehicle_type = str(data.get("vehicle_type", ""))
    owner_phone = data.get("owner_phone")

    session_obj = check_in_vehicle(
        vehicle_number=vehicle_number,
        vehicle_type=vehicle_type,
        owner_phone=str(owner_phone) if owner_phone else None,
    )
    return jsonify(session_obj.to_dict()), 201


@api_bp.post("/sessions/check-out")
@login_required
def api_check_out():
    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")
    vehicle_number = data.get("vehicle_number")

    session_obj = check_out_vehicle(
        session_id=int(session_id) if session_id is not None else None,
        vehicle_number=str(vehicle_number) if vehicle_number else None,
    )
    return jsonify(session_obj.to_dict()), 200


@api_bp.get("/sessions")
@login_required
def list_sessions():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip().upper()
    v_type = request.args.get("vehicle_type", "").strip().upper()

    query = ParkingSession.query
    if q:
        pattern = f"%{q.upper()}%"
        query = query.filter(
            or_(
                ParkingSession.vehicle_number.ilike(pattern),
                ParkingSession.ticket_code.ilike(pattern),
            )
        )
    if status in {"ACTIVE", "COMPLETED"}:
        query = query.filter(ParkingSession.status == status)
    if v_type in {"2W", "4W", "EV"}:
        query = query.filter(ParkingSession.vehicle_type == v_type)

    sessions = query.order_by(ParkingSession.entry_time.desc()).limit(100).all()
    return jsonify([s.to_dict() for s in sessions]), 200


@api_bp.get("/tariffs")
@login_required
def get_tariffs():
    rules = TariffRule.query.order_by(TariffRule.id.asc()).all()
    return jsonify([r.to_dict() for r in rules]), 200


@api_bp.put("/tariffs/<string:vehicle_type>")
@login_required
def update_tariff(vehicle_type: str):
    v_type = vehicle_type.upper().strip()
    rule = TariffRule.query.filter_by(vehicle_type=v_type).first()
    if not rule:
        return jsonify({"error": "Tariff rule not found."}), 404

    data = request.get_json(silent=True) or {}
    try:
        base_fee = Decimal(str(data.get("base_fee", rule.base_fee)))
        hourly_rate = Decimal(str(data.get("hourly_rate", rule.hourly_rate)))
        daily_max_cap = Decimal(str(data.get("daily_max_cap", rule.daily_max_cap)))
        grace_mins = int(data.get("grace_period_mins", rule.grace_period_mins))
    except (InvalidOperation, ValueError, TypeError):
        return jsonify({"error": "Invalid numeric values in tariff update."}), 400

    if base_fee < 0 or hourly_rate < 0 or daily_max_cap < 0 or grace_mins < 0:
        return jsonify({"error": "Tariff values cannot be negative."}), 400

    rule.base_fee = base_fee
    rule.hourly_rate = hourly_rate
    rule.daily_max_cap = daily_max_cap
    rule.grace_period_mins = grace_mins
    db.session.commit()
    return jsonify(rule.to_dict()), 200
