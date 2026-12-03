import random
import uuid
from datetime import datetime, timedelta, timezone
from app import create_app
from app.extensions import db
from app.models.parking import ParkingSession, ParkingSlot
from app.routes.auth import ensure_default_admin
from app.services.billing_service import calculate_parking_fee, ensure_default_tariffs

SLOTS_SPEC = [
    ("Zone A (2W)", "2W", "A", 12),
    ("Zone B (4W)", "4W", "B", 18),
    ("Zone C (EV)", "EV", "C", 6),
]

SAMPLE_PLATES = [
    "GJ06AB1234", "GJ01CD5678", "GJ05EF9012", "GJ06GH3456", "GJ18JK7890",
    "MH02LM4321", "GJ06NP8765", "GJ01QR2468", "GJ03ST1357", "GJ06UV9753",
    "GJ05WX8642", "GJ27YZ1122", "GJ06AA3344", "GJ01BB5566", "GJ06CC7788",
]


def seed_database() -> None:
    app = create_app("development")
    with app.app_context():
        ensure_default_admin()
        ensure_default_tariffs()

        if ParkingSlot.query.count() > 0:
            print("Database already contains parking slots. Skipping slot seeding.")
            return

        slots: list[ParkingSlot] = []
        for zone_name, v_type, prefix, count in SLOTS_SPEC:
            for idx in range(1, count + 1):
                status = "MAINTENANCE" if (prefix == "B" and idx == 18) else "AVAILABLE"
                slots.append(
                    ParkingSlot(
                        slot_code=f"{prefix}-{idx:02d}",
                        floor_zone=zone_name,
                        vehicle_type=v_type,
                        status=status,
                    )
                )
        db.session.add_all(slots)
        db.session.flush()

        now = datetime.now(timezone.utc)

        # 1. Create 220 historical completed sessions across the last 7 days
        history_sessions: list[ParkingSession] = []
        for i in range(220):
            slot = random.choice(slots)
            days_ago = random.randint(0, 6)
            entry_hour = random.choices(
                population=list(range(24)),
                weights=[1, 1, 1, 1, 1, 2, 3, 5, 8, 10, 9, 8, 7, 8, 7, 6, 8, 10, 9, 6, 4, 3, 2, 1],
                k=1,
            )[0]
            entry_time = (now - timedelta(days=days_ago)).replace(
                hour=entry_hour, minute=random.randint(0, 59), second=0, microsecond=0
            )
            stay_mins = random.randint(25, 420)
            exit_time = entry_time + timedelta(minutes=stay_mins)
            if exit_time > now:
                exit_time = now - timedelta(minutes=random.randint(5, 30))
                if exit_time <= entry_time:
                    entry_time = exit_time - timedelta(minutes=45)

            duration, fee = calculate_parking_fee(slot.vehicle_type, entry_time, exit_time)
            plate = f"GJ06{random.choice(['AB', 'CD', 'EF', 'GH', 'JK'])}{random.randint(1000, 9999)}"
            history_sessions.append(
                ParkingSession(
                    ticket_code=f"SP-HIST-{i:04d}",
                    vehicle_number=plate,
                    vehicle_type=slot.vehicle_type,
                    owner_phone=f"+91 98{random.randint(10000000, 99999999)}",
                    slot_id=slot.id,
                    entry_time=entry_time,
                    exit_time=exit_time,
                    duration_minutes=duration,
                    total_fee=fee,
                    status="COMPLETED",
                )
            )
        db.session.add_all(history_sessions)

        # 2. Occupy 8 bays with currently active vehicles
        available_bays = [s for s in slots if s.status == "AVAILABLE"]
        active_bays = random.sample(available_bays, k=8)
        for idx, bay in enumerate(active_bays):
            bay.status = "OCCUPIED"
            db.session.add(
                ParkingSession(
                    ticket_code=f"SP-{now.strftime('%y%m%d')}-{uuid.uuid4().hex[:5].upper()}",
                    vehicle_number=SAMPLE_PLATES[idx],
                    vehicle_type=bay.vehicle_type,
                    owner_phone=f"+91 97{random.randint(10000000, 99999999)}",
                    slot_id=bay.id,
                    entry_time=now - timedelta(minutes=random.randint(18, 195)),
                    status="ACTIVE",
                )
            )

        db.session.commit()
        print("Seeded 36 parking bays, 220 completed sessions, and 8 active vehicles.")


if __name__ == "__main__":
    seed_database()
