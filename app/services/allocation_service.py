import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.extensions import db
from app.models.parking import ParkingSession, ParkingSlot
from app.services.billing_service import calculate_parking_fee


class ParkingError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def normalize_plate(vehicle_number: str) -> str:
    return "".join(vehicle_number.upper().split())


def check_in_vehicle(vehicle_number: str, vehicle_type: str, owner_phone: str | None = None) -> ParkingSession:
    plate = normalize_plate(vehicle_number)
    v_type = vehicle_type.upper().strip()

    if len(plate) < 4:
        raise ParkingError("Enter a valid vehicle registration number.", 400)
    if v_type not in {"2W", "4W", "EV"}:
        raise ParkingError("Vehicle type must be 2W, 4W, or EV.", 400)

    existing = ParkingSession.query.filter_by(vehicle_number=plate, status="ACTIVE").first()
    if existing:
        raise ParkingError(
            f"Vehicle {plate} is already parked in slot {existing.slot.slot_code} (Ticket {existing.ticket_code}).",
            409,
        )

    try:
        stmt = (
            select(ParkingSlot)
            .where(ParkingSlot.vehicle_type == v_type, ParkingSlot.status == "AVAILABLE")
            .order_by(ParkingSlot.slot_code.asc())
            .limit(1)
            .with_for_update()
        )
        slot = db.session.scalar(stmt)
        if not slot:
            raise ParkingError(f"No {v_type} parking slots currently available.", 409)

        slot.status = "OCCUPIED"
        ticket_code = f"SP-{datetime.now(timezone.utc).strftime('%y%m%d')}-{uuid.uuid4().hex[:5].upper()}"

        session_obj = ParkingSession(
            ticket_code=ticket_code,
            vehicle_number=plate,
            vehicle_type=v_type,
            owner_phone=owner_phone.strip() if owner_phone else None,
            slot_id=slot.id,
            status="ACTIVE",
        )
        db.session.add(session_obj)
        db.session.commit()
        return session_obj
    except IntegrityError:
        db.session.rollback()
        raise ParkingError(f"Vehicle {plate} already has an active session.", 409)
    except ParkingError:
        db.session.rollback()
        raise


def check_out_vehicle(session_id: int | None = None, vehicle_number: str | None = None) -> ParkingSession:
    query = ParkingSession.query.filter_by(status="ACTIVE")
    if session_id is not None:
        active_session = query.filter_by(id=session_id).first()
    elif vehicle_number:
        active_session = query.filter_by(vehicle_number=normalize_plate(vehicle_number)).first()
    else:
        raise ParkingError("Provide a session ID or vehicle number to check out.", 400)

    if not active_session:
        raise ParkingError("No active parking session found for this vehicle.", 404)

    exit_time = datetime.now(timezone.utc)
    duration_mins, total_fee = calculate_parking_fee(
        active_session.vehicle_type, active_session.entry_time, exit_time
    )

    active_session.exit_time = exit_time
    active_session.duration_minutes = duration_mins
    active_session.total_fee = total_fee
    active_session.status = "COMPLETED"

    slot = db.session.get(ParkingSlot, active_session.slot_id)
    if slot:
        slot.status = "AVAILABLE"

    db.session.commit()
    return active_session


def update_slot_status(slot_id: int, new_status: str) -> ParkingSlot:
    status_clean = new_status.upper().strip()
    if status_clean not in {"AVAILABLE", "MAINTENANCE"}:
        raise ParkingError("Manual status can only be set to AVAILABLE or MAINTENANCE.", 400)

    slot = db.session.get(ParkingSlot, slot_id)
    if not slot:
        raise ParkingError("Parking slot not found.", 404)
    if slot.status == "OCCUPIED":
        raise ParkingError("Cannot modify an occupied slot before vehicle checkout.", 409)

    slot.status = status_clean
    db.session.commit()
    return slot
