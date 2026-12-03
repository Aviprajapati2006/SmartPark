from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import CheckConstraint, Index, Numeric, String, DateTime, Integer, ForeignKey, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash
from app.extensions import db


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Admin(db.Model):
    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False, default="Facility Manager")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)


class ParkingSlot(db.Model):
    __tablename__ = "parking_slots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slot_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    floor_zone: Mapped[str] = mapped_column(String(30), nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="AVAILABLE", index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    sessions: Mapped[list["ParkingSession"]] = relationship(back_populates="slot")

    __table_args__ = (
        CheckConstraint("status IN ('AVAILABLE', 'OCCUPIED', 'MAINTENANCE')", name="ck_slot_status"),
        CheckConstraint("vehicle_type IN ('2W', '4W', 'EV')", name="ck_slot_vehicle_type"),
    )

    def to_dict(self) -> dict:
        active_session = next((s for s in self.sessions if s.status == "ACTIVE"), None)
        return {
            "id": self.id,
            "slot_code": self.slot_code,
            "floor_zone": self.floor_zone,
            "vehicle_type": self.vehicle_type,
            "status": self.status,
            "active_session": active_session.to_dict() if active_session else None,
        }


class TariffRule(db.Model):
    __tablename__ = "tariff_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_type: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    base_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    hourly_rate: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    grace_period_mins: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    daily_max_cap: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "vehicle_type": self.vehicle_type,
            "base_fee": float(self.base_fee),
            "hourly_rate": float(self.hourly_rate),
            "grace_period_mins": self.grace_period_mins,
            "daily_max_cap": float(self.daily_max_cap),
        }


class ParkingSession(db.Model):
    __tablename__ = "parking_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    vehicle_number: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    vehicle_type: Mapped[str] = mapped_column(String(10), nullable=False)
    owner_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    slot_id: Mapped[int] = mapped_column(ForeignKey("parking_slots.id"), nullable=False)

    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    exit_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="ACTIVE", nullable=False, index=True)

    slot: Mapped["ParkingSlot"] = relationship(back_populates="sessions")

    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'COMPLETED')", name="ck_session_status"),
        Index(
            "uq_active_vehicle_session",
            "vehicle_number",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "ticket_code": self.ticket_code,
            "vehicle_number": self.vehicle_number,
            "vehicle_type": self.vehicle_type,
            "owner_phone": self.owner_phone or "—",
            "slot_id": self.slot_id,
            "slot_code": self.slot.slot_code if self.slot else None,
            "floor_zone": self.slot.floor_zone if self.slot else None,
            "entry_time": self.entry_time.isoformat(),
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "duration_minutes": self.duration_minutes,
            "total_fee": float(self.total_fee),
            "status": self.status,
        }
