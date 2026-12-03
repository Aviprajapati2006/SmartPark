import math
from datetime import datetime, timezone
from decimal import Decimal
from app.extensions import db
from app.models.parking import TariffRule

DEFAULT_TARIFFS = [
    {"vehicle_type": "2W", "base_fee": Decimal("20.00"), "hourly_rate": Decimal("10.00"), "grace_period_mins": 15, "daily_max_cap": Decimal("120.00")},
    {"vehicle_type": "4W", "base_fee": Decimal("50.00"), "hourly_rate": Decimal("30.00"), "grace_period_mins": 15, "daily_max_cap": Decimal("350.00")},
    {"vehicle_type": "EV", "base_fee": Decimal("60.00"), "hourly_rate": Decimal("40.00"), "grace_period_mins": 15, "daily_max_cap": Decimal("450.00")},
]


def ensure_default_tariffs() -> None:
    """Seed initial pricing rules if the tariff_rules table is empty."""
    if TariffRule.query.count() == 0:
        for item in DEFAULT_TARIFFS:
            db.session.add(TariffRule(**item))
        db.session.commit()


def calculate_parking_fee(vehicle_type: str, entry_time: datetime, exit_time: datetime) -> tuple[int, Decimal]:
    """
    Compute billable duration in minutes and total fee (INR):
    1. Free exit if stay <= grace_period_mins.
    2. First hour charged at base_fee; each additional started hour adds hourly_rate.
    3. Total charge capped per 24-hour block at daily_max_cap.
    """
    if entry_time.tzinfo is None:
        entry_time = entry_time.replace(tzinfo=timezone.utc)
    if exit_time.tzinfo is None:
        exit_time = exit_time.replace(tzinfo=timezone.utc)

    elapsed_seconds = max(0, (exit_time - entry_time).total_seconds())
    duration_minutes = math.ceil(elapsed_seconds / 60)

    rule = TariffRule.query.filter_by(vehicle_type=vehicle_type).first()
    if not rule:
        ensure_default_tariffs()
        rule = TariffRule.query.filter_by(vehicle_type=vehicle_type).first()

    if duration_minutes <= rule.grace_period_mins:
        return duration_minutes, Decimal("0.00")

    total_hours = max(1, math.ceil(duration_minutes / 60))
    full_days, remaining_hours = divmod(total_hours, 24)

    fee = Decimal(full_days) * rule.daily_max_cap
    if remaining_hours > 0:
        partial_day_fee = rule.base_fee + (Decimal(remaining_hours - 1) * rule.hourly_rate)
        fee += min(partial_day_fee, rule.daily_max_cap)

    return duration_minutes, fee.quantize(Decimal("0.01"))
