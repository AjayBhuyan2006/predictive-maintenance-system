"""SQLAlchemy 2.x models. See docs/DATABASE.md for the ER diagram and design notes."""

import uuid
from datetime import date, datetime

from sqlalchemy import (JSON, CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, MetaData, String,
                        UniqueConstraint, func, text)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import DateTime

ROLES = ("viewer", "operator", "admin")            # in increasing order of permission
MACHINE_TYPES = ("L", "M", "H")
MACHINE_STATUSES = ("active", "maintenance", "inactive", "retired")
RISK_LEVELS = ("LOW", "MEDIUM", "HIGH", "CRITICAL")    # in increasing order
ALERT_TYPES = ("predicted_failure", "elevated_risk")
ALERT_STATUSES = ("open", "acknowledged", "resolved")


def _in(column, values):
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "pk": "pk_%(table_name)s", "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ix": "ix_%(table_name)s_%(column_0_N_name)s", "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"})
    type_annotation_map = {datetime: DateTime(timezone=True)}


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_in("role", ROLES), name="role"),
                      CheckConstraint("email = lower(email)", name="email_lowercase"))

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Machine(Base):
    __tablename__ = "machines"
    __table_args__ = (CheckConstraint(_in("machine_type", MACHINE_TYPES), name="machine_type"),
                      CheckConstraint(_in("status", MACHINE_STATUSES), name="status"))

    id: Mapped[int] = mapped_column(primary_key=True)
    machine_code: Mapped[str] = mapped_column(String(50), unique=True)
    machine_name: Mapped[str] = mapped_column(String(100))
    machine_type: Mapped[str] = mapped_column(String(1))
    location: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), server_default="active")
    installation_date: Mapped[date | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    deleted_at: Mapped[datetime | None]           # soft delete: history is kept


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (
        UniqueConstraint("id", "machine_id"),     # target of the composite key on predictions
        CheckConstraint(_in("machine_type", MACHINE_TYPES), name="machine_type"),
        CheckConstraint("air_temperature_k BETWEEN 200 AND 400", name="air_temperature"),
        CheckConstraint("process_temperature_k BETWEEN 200 AND 450", name="process_temperature"),
        CheckConstraint("process_temperature_k > air_temperature_k", name="temperature_order"),
        CheckConstraint("rotational_speed_rpm > 0 AND rotational_speed_rpm <= 20000", name="rotational_speed"),
        CheckConstraint("torque_nm > 0 AND torque_nm <= 1000", name="torque"),
        CheckConstraint("tool_wear_min BETWEEN 0 AND 10000", name="tool_wear"),
        Index(None, "machine_id", "recorded_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="RESTRICT"))
    machine_type: Mapped[str] = mapped_column(String(1))     # value the model saw, even if the machine is edited later
    air_temperature_k: Mapped[float]
    process_temperature_k: Mapped[float]
    rotational_speed_rpm: Mapped[float]
    torque_nm: Mapped[float]
    tool_wear_min: Mapped[float]
    recorded_at: Mapped[datetime]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Prediction(Base):
    """machine_id and sensor_reading_id are both NULL for ad-hoc predictions (POST /predictions)."""

    __tablename__ = "predictions"
    __table_args__ = (
        ForeignKeyConstraint(["sensor_reading_id", "machine_id"], ["sensor_readings.id", "sensor_readings.machine_id"],
                             ondelete="RESTRICT"),
        UniqueConstraint("id", "machine_id"),     # target of the composite key on alerts
        CheckConstraint("(machine_id IS NULL) = (sensor_reading_id IS NULL)", name="machine_with_reading"),
        CheckConstraint("predicted_failure IN (0, 1)", name="predicted_failure"),
        CheckConstraint("failure_probability BETWEEN 0 AND 1", name="failure_probability"),
        CheckConstraint(_in("risk_level", RISK_LEVELS), name="risk_level"),
        Index(None, "machine_id", "created_at"),
        Index(None, "risk_level", "created_at"),
        Index(None, "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    machine_id: Mapped[int | None]
    sensor_reading_id: Mapped[int | None] = mapped_column(unique=True)
    predicted_failure: Mapped[int]
    failure_probability: Mapped[float]
    risk_level: Mapped[str] = mapped_column(String(10))
    model_version: Mapped[str] = mapped_column(String(20))
    objective: Mapped[str] = mapped_column(String(1))
    alert_threshold: Mapped[float]
    warnings: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class MaintenanceAlert(Base):
    __tablename__ = "maintenance_alerts"
    __table_args__ = (
        ForeignKeyConstraint(["prediction_id", "machine_id"], ["predictions.id", "predictions.machine_id"],
                             ondelete="RESTRICT"),
        CheckConstraint(_in("alert_type", ALERT_TYPES), name="alert_type"),
        CheckConstraint(_in("severity", RISK_LEVELS), name="severity"),
        CheckConstraint(_in("status", ALERT_STATUSES), name="status"),
        CheckConstraint("(status = 'resolved') = (resolved_at IS NOT NULL)", name="resolved_at"),
        # At most one unresolved alert per machine and condition, enforced by the database.
        Index("uq_alert_active_condition", "machine_id", "alert_type", unique=True,
              postgresql_where=text("status <> 'resolved'")),
        Index(None, "status", "created_at"),
        Index(None, "machine_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="RESTRICT"))
    prediction_id: Mapped[uuid.UUID] = mapped_column(unique=True)     # the prediction that opened the alert
    alert_type: Mapped[str] = mapped_column(String(30))
    severity: Mapped[str] = mapped_column(String(10))
    message: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), server_default="open")
    occurrence_count: Mapped[int] = mapped_column(server_default="1")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    acknowledged_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[datetime | None]
