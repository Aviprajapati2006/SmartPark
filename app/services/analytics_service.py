from collections import Counter
from datetime import datetime, timedelta, timezone
from sqlalchemy import func
from app.extensions import db
from app.models.parking import ParkingSession, ParkingSlot


def get_dashboard_summary() -> dict:
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    total_slots = ParkingSlot.query.count()
    occupied_slots = ParkingSlot.query.filter_by(status="OCCUPIED").count()
    maintenance_slots = ParkingSlot.query.filter_by(status="MAINTENANCE").count()
    available_slots = ParkingSlot.query.filter_by(status="AVAILABLE").count()

    operational_slots = max(1, total_slots - maintenance_slots)
    occupancy_pct = round((occupied_slots / operational_slots) * 100, 1) if total_slots else 0.0

    today_revenue = (
        db.session.query(func.coalesce(func.sum(ParkingSession.total_fee), 0))
        .filter(ParkingSession.status == "COMPLETED", ParkingSession.exit_time >= today_start)
        .scalar()
    )
    total_revenue = (
        db.session.query(func.coalesce(func.sum(ParkingSession.total_fee), 0))
        .filter(ParkingSession.status == "COMPLETED")
        .scalar()
    )

    seven_days_ago = today_start - timedelta(days=6)
    recent_completed = ParkingSession.query.filter(
        ParkingSession.status == "COMPLETED",
        ParkingSession.exit_time >= seven_days_ago,
    ).all()

    daily_map = {(today_start - timedelta(days=i)).strftime("%d %b"): 0.0 for i in range(6, -1, -1)}
    for s in recent_completed:
        if s.exit_time:
            label = s.exit_time.astimezone(timezone.utc).strftime("%d %b")
            if label in daily_map:
                daily_map[label] += float(s.total_fee)

    type_counts = dict(
        db.session.query(ParkingSession.vehicle_type, func.count(ParkingSession.id))
        .group_by(ParkingSession.vehicle_type)
        .all()
    )

    all_entries = db.session.query(ParkingSession.entry_time).all()
    hour_counter = Counter(dt[0].hour for dt in all_entries if dt[0] is not None)
    hourly_labels = [f"{h:02d}:00" for h in range(24)]
    hourly_counts = [hour_counter.get(h, 0) for h in range(24)]

    return {
        "kpis": {
            "total_slots": total_slots,
            "available_slots": available_slots,
            "occupied_slots": occupied_slots,
            "maintenance_slots": maintenance_slots,
            "occupancy_pct": occupancy_pct,
            "today_revenue": round(float(today_revenue), 2),
            "total_revenue": round(float(total_revenue), 2),
        },
        "charts": {
            "daily_revenue": {
                "labels": list(daily_map.keys()),
                "values": [round(v, 2) for v in daily_map.values()],
            },
            "vehicle_distribution": {
                "labels": ["2-Wheeler (2W)", "4-Wheeler (4W)", "Electric (EV)"],
                "values": [
                    type_counts.get("2W", 0),
                    type_counts.get("4W", 0),
                    type_counts.get("EV", 0),
                ],
            },
            "peak_hours": {
                "labels": hourly_labels,
                "values": hourly_counts,
            },
        },
    }
