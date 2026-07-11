"""Pydantic v2 schemas — request/response contracts for the API.

These shape backend data to exactly what the existing dashboard (app.js) renders,
while also exposing the richer plan.md outputs (confidence, assumptions, etc.).
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


# --- Evidence & risk ---

class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    source: str
    note: str
    reliability: float
    freshness_minutes: int
    owner: str = "Risk Intelligence"
    status: str = "ingested"


class RiskEventOut(BaseModel):
    event_type: str
    title: str
    affected_corridor: str
    risk_score: float
    confidence: float
    affected_import_share: float
    recommended_action: str
    evidence: list[EvidenceOut] = Field(default_factory=list)


# --- Digital twin (map) ---

class TwinNode(BaseModel):
    id: str
    label: str
    kind: str               # chokepoint|port|refinery|supplier
    x: float                # canvas-space x (0..1200)
    y: float                # canvas-space y (0..560)
    lat: float
    lon: float
    is_risk: bool = False


class TwinRoute(BaseModel):
    id: str
    node_ids: list[str]
    color: str
    width: int
    kind: str               # active|alternate


class TwinGraph(BaseModel):
    nodes: list[TwinNode]
    routes: list[TwinRoute]


# --- Scenario ---

class ScenarioRequest(BaseModel):
    scenario_type: str = "hormuz_partial"
    severity: int = Field(62, ge=30, le=90)
    duration: Literal[7, 14, 30] = 14


class ScenarioResult(BaseModel):
    scenario_type: str
    severity: int
    duration: int
    supply_gap_mb: float
    release_rate_mbd: float
    coverage_days: int
    price_impact_pct: int
    confidence_pct: int
    refinery_run_rate_impact_pct: float
    route_delay_days: float
    reserve_pressure_pct: float
    economic_impact_usd_bn_low: float
    economic_impact_usd_bn_high: float
    urgency: str
    assumptions: list[str]


# --- Procurement ---

class ProcurementOption(BaseModel):
    rank: int
    route: str
    compatibility: int
    delay_days: int
    premium_pct: float
    risk: int
    score: float
    recommendation: str
    explanation: str


# --- Reserve ---

class ReserveDay(BaseModel):
    day: int
    remaining_mb: float
    percent: float


class ReservePlan(BaseModel):
    release_rate_mbd: float
    coverage_days: int
    exhaustion_day: Optional[int]
    emergency_warning: Optional[str]
    refill_recommendation: str
    schedule: list[ReserveDay]


# --- Brief ---

class BriefOut(BaseModel):
    text: str
    generated_by: str        # "llm" | "template"
    confidence_pct: int
    human_approval_required: bool = True


# --- Agents / orchestration ---

class AgentRun(BaseModel):
    agent: str
    summary: str
    detail: dict = Field(default_factory=dict)


class OrchestrationResult(BaseModel):
    risk: RiskEventOut
    scenario: ScenarioResult
    reserve: ReservePlan
    procurement: list[ProcurementOption]
    actions: list[str]
    brief: BriefOut
    agent_runs: list[AgentRun]
    human_approval_required: bool = True


# --- Audit ---

class AuditEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    actor: str
    action: str
    message: str
    created_at: datetime


class AuditCreate(BaseModel):
    action: str = "note"
    message: str


# --- Auth ---

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    username: str
    full_name: str
    role: str
