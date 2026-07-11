"""SQLAlchemy ORM models — every core entity from plan.md §2 (Supply Chain Digital Twin).

Relationships (plan §2 "Core Relationships") are captured either as foreign keys or
via the association tables below, and are re-projected into the knowledge graph.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Table,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --- Association tables (many-to-many relationships from plan §2) ---

supplier_grade = Table(
    "supplier_grade",
    Base.metadata,
    Column("supplier_id", ForeignKey("suppliers.id"), primary_key=True),
    Column("crude_grade_id", ForeignKey("crude_grades.id"), primary_key=True),
)

refinery_grade = Table(
    "refinery_grade",
    Base.metadata,
    Column("refinery_id", ForeignKey("refineries.id"), primary_key=True),
    Column("crude_grade_id", ForeignKey("crude_grades.id"), primary_key=True),
)

route_chokepoint = Table(
    "route_chokepoint",
    Base.metadata,
    Column("route_id", ForeignKey("routes.id"), primary_key=True),
    Column("chokepoint_id", ForeignKey("chokepoints.id"), primary_key=True),
)


class CrudeGrade(Base):
    __tablename__ = "crude_grades"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    api_gravity: Mapped[float] = mapped_column(Float, default=32.0)
    sulphur_pct: Mapped[float] = mapped_column(Float, default=1.5)


class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    country: Mapped[str] = mapped_column(String, nullable=False)
    company: Mapped[str] = mapped_column(String, default="")
    reliability: Mapped[float] = mapped_column(Float, default=0.8)   # 0..1
    lat: Mapped[float] = mapped_column(Float, default=0.0)
    lon: Mapped[float] = mapped_column(Float, default=0.0)
    grades: Mapped[list[CrudeGrade]] = relationship(secondary=supplier_grade)


class Chokepoint(Base):
    __tablename__ = "chokepoints"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    lat: Mapped[float] = mapped_column(Float, default=0.0)
    lon: Mapped[float] = mapped_column(Float, default=0.0)
    base_risk: Mapped[float] = mapped_column(Float, default=30.0)    # 0..100


class Port(Base):
    __tablename__ = "ports"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    country: Mapped[str] = mapped_column(String, default="India")
    lat: Mapped[float] = mapped_column(Float, default=0.0)
    lon: Mapped[float] = mapped_column(Float, default=0.0)
    capacity_mbd: Mapped[float] = mapped_column(Float, default=2.0)  # million barrels/day
    congestion: Mapped[float] = mapped_column(Float, default=0.2)    # 0..1


class Refinery(Base):
    __tablename__ = "refineries"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    port_id: Mapped[str | None] = mapped_column(ForeignKey("ports.id"), nullable=True)
    lat: Mapped[float] = mapped_column(Float, default=0.0)
    lon: Mapped[float] = mapped_column(Float, default=0.0)
    demand_mbd: Mapped[float] = mapped_column(Float, default=1.0)
    coastal: Mapped[bool] = mapped_column(Boolean, default=True)
    alternate_flexibility: Mapped[float] = mapped_column(Float, default=0.5)  # 0..1
    port: Mapped[Port | None] = relationship()
    accepted_grades: Mapped[list[CrudeGrade]] = relationship(secondary=refinery_grade)


class Route(Base):
    __tablename__ = "routes"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    origin: Mapped[str] = mapped_column(String, nullable=False)      # supplier/region id
    destination: Mapped[str] = mapped_column(String, nullable=False)  # port/refinery id
    distance_nm: Mapped[float] = mapped_column(Float, default=0.0)
    base_transit_days: Mapped[float] = mapped_column(Float, default=10.0)
    maritime_risk: Mapped[float] = mapped_column(Float, default=20.0)  # 0..100
    waypoints: Mapped[list] = mapped_column(JSON, default=list)        # [[lat,lon],...]
    chokepoints: Mapped[list[Chokepoint]] = relationship(secondary=route_chokepoint)


class Tanker(Base):
    __tablename__ = "tankers"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    capacity_mb: Mapped[float] = mapped_column(Float, default=2.0)
    route_id: Mapped[str | None] = mapped_column(ForeignKey("routes.id"), nullable=True)
    available: Mapped[bool] = mapped_column(Boolean, default=True)


class Pipeline(Base):
    __tablename__ = "pipelines"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    capacity_mbd: Mapped[float] = mapped_column(Float, default=0.5)
    from_id: Mapped[str] = mapped_column(String, default="")
    to_id: Mapped[str] = mapped_column(String, default="")


class StrategicReserve(Base):
    __tablename__ = "strategic_reserves"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    inventory_mb: Mapped[float] = mapped_column(Float, default=9.8)
    max_daily_release_mb: Mapped[float] = mapped_column(Float, default=1.45)
    refill_cost_per_mb: Mapped[float] = mapped_column(Float, default=1.0)


class ProcurementContract(Base):
    __tablename__ = "procurement_contracts"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.id"))
    volume_mbd: Mapped[float] = mapped_column(Float, default=0.5)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class RiskEvent(Base):
    __tablename__ = "risk_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String, default="hormuz_disruption")
    title: Mapped[str] = mapped_column(String, default="")
    affected_corridor: Mapped[str] = mapped_column(String, default="")
    risk_score: Mapped[float] = mapped_column(Float, default=50.0)
    confidence: Mapped[float] = mapped_column(Float, default=0.8)
    affected_import_share: Mapped[float] = mapped_column(Float, default=43.0)
    recommended_action: Mapped[str] = mapped_column(String, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)


class Evidence(Base):
    __tablename__ = "evidence"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")
    reliability: Mapped[float] = mapped_column(Float, default=0.8)
    freshness_minutes: Mapped[int] = mapped_column(Integer, default=10)
    owner: Mapped[str] = mapped_column(String, default="Risk Intelligence")
    status: Mapped[str] = mapped_column(String, default="ingested")
    fallback_source: Mapped[str] = mapped_column(String, default="")
    last_validation: Mapped[str] = mapped_column(String, default="passed")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class ScenarioRun(Base):
    __tablename__ = "scenario_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scenario_type: Mapped[str] = mapped_column(String, default="hormuz_partial")
    severity: Mapped[int] = mapped_column(Integer, default=62)
    duration_days: Mapped[int] = mapped_column(Integer, default=14)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class Recommendation(Base):
    __tablename__ = "recommendations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String, default="action")
    text: Mapped[str] = mapped_column(Text, default="")
    rationale: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float] = mapped_column(Float, default=0.8)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    approved_by: Mapped[str] = mapped_column(String, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class AuditEntry(Base):
    __tablename__ = "audit_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor: Mapped[str] = mapped_column(String, default="system")
    action: Mapped[str] = mapped_column(String, default="")
    message: Mapped[str] = mapped_column(Text, default="")
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String, default="")
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String, default="viewer")  # viewer|analyst|approver|admin
    disabled: Mapped[bool] = mapped_column(Boolean, default=False)
