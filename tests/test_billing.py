from datetime import datetime, timedelta, timezone
from decimal import Decimal
from app.services.billing_service import calculate_parking_fee


def test_grace_period_is_free(app):
    with app.app_context():
        entry = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)
        exit_t = entry + timedelta(minutes=14)
        mins, fee = calculate_parking_fee("4W", entry, exit_t)
        assert mins == 14
        assert fee == Decimal("0.00")


def test_ceiling_hour_tariff_calculation(app):
    with app.app_context():
        entry = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)
        # 2 hours 10 mins -> billed as 3 hours: base (50) + 2 * hourly (30) = 110.00
        exit_t = entry + timedelta(hours=2, minutes=10)
        mins, fee = calculate_parking_fee("4W", entry, exit_t)
        assert mins == 130
        assert fee == Decimal("110.00")


def test_daily_max_cap_applied(app):
    with app.app_context():
        entry = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)
        exit_t = entry + timedelta(hours=18)
        _, fee = calculate_parking_fee("4W", entry, exit_t)
        assert fee == Decimal("350.00")
