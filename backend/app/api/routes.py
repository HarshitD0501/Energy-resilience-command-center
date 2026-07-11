"""Core platform API — risk, digital twin, scenario, procurement, reserve, brief,
agents/orchestration, evidence, audit, ingestion, and health.

Read endpoints are open (dashboard viewing); state-changing/approval endpoints require
auth and, where noted, the `approver` role (plan governance).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..agents import Orchestrator
from ..auth.deps import get_current_user, require_role
from ..bus import get_bus
from ..db.session import get_session
from ..domain import models as m
from ..domain import schemas as sc
from ..governance import audit as audit_svc
from ..governance import metrics
from ..graph import get_graph
from ..graph.builder import twin_projection
from ..services import procurement as procurement_svc
from ..services import reserve as reserve_svc
from ..services import risk_intelligence, scenario_engine
from ..services.rag import get_index

router = APIRouter(prefix="/api", tags=["platform"])


# --- Health ---

@router.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "energy-resilience"}


# --- Risk Intelligence (§1) ---

@router.get("/risk", response_model=sc.RiskEventOut)
def get_risk(db: Session = Depends(get_session)) -> sc.RiskEventOut:
    evidence = db.scalars(select(m.Evidence)).all()
    ev_dicts = [{"source": e.source, "note": e.note, "reliability": e.reliability,
                 "freshness_minutes": e.freshness_minutes, "owner": e.owner} for e in evidence]
    chokepoint = db.get(m.Chokepoint, "hormuz")
    risk_event = db.scalar(select(m.RiskEvent).order_by(m.RiskEvent.id.desc()))
    alert = risk_intelligence.score_alert(
        chokepoint_risk=chokepoint.base_risk if chokepoint else 86.0,
        evidence=ev_dicts,
        affected_import_share=risk_event.affected_import_share if risk_event else 43.0,
    )
    return sc.RiskEventOut(
        event_type=alert.event_type, title=alert.title, affected_corridor=alert.affected_corridor,
        risk_score=alert.risk_score, confidence=alert.confidence,
        affected_import_share=alert.affected_import_share, recommended_action=alert.recommended_action,
        evidence=[sc.EvidenceOut(**e) for e in ev_dicts],
    )


# --- Digital Twin (§2) ---

@router.get("/twin", response_model=sc.TwinGraph)
def get_twin(db: Session = Depends(get_session)) -> sc.TwinGraph:
    proj = twin_projection(db)
    return sc.TwinGraph(
        nodes=[sc.TwinNode(**n) for n in proj["nodes"]],
        routes=[sc.TwinRoute(**r) for r in proj["routes"]],
    )


@router.get("/twin/impact")
def twin_impact(chokepoint: str = "hormuz") -> dict:
    """Knowledge-graph impact query: what is affected if this chokepoint is disrupted."""
    return get_graph().affected_by_risk(chokepoint)


# --- Scenario Simulation (§3) ---

@router.post("/scenario", response_model=sc.ScenarioResult)
def run_scenario(req: sc.ScenarioRequest) -> sc.ScenarioResult:
    result = scenario_engine.run(req.severity, req.duration, req.scenario_type)
    metrics.observe_scenario(req.scenario_type)
    return sc.ScenarioResult(**result.to_dict())


@router.get("/scenario/catalog")
def scenario_catalog() -> dict:
    return {"scenarios": [
        {"key": k, "label": v["label"]} for k, v in scenario_engine.SCENARIO_PROFILES.items()
    ]}


# --- Procurement (§4) ---

@router.get("/procurement", response_model=list[sc.ProcurementOption])
def get_procurement() -> list[sc.ProcurementOption]:
    return [sc.ProcurementOption(**o.to_dict()) for o in procurement_svc.rank()]


# --- Strategic Reserve (§5) ---

@router.post("/reserve", response_model=sc.ReservePlan)
def get_reserve(req: sc.ScenarioRequest) -> sc.ReservePlan:
    scenario = scenario_engine.run(req.severity, req.duration, req.scenario_type)
    plan = reserve_svc.plan(release_rate=scenario.release_rate_mbd, duration=req.duration)
    return sc.ReservePlan(**plan.to_dict())


# --- Evidence / RAG (§6) ---

@router.get("/evidence")
def get_evidence(db: Session = Depends(get_session)) -> dict:
    evidence = db.scalars(select(m.Evidence)).all()
    return {"evidence": [
        {"source": e.source, "note": e.note, "reliability": e.reliability,
         "freshness_minutes": e.freshness_minutes, "owner": e.owner,
         "fallback_source": e.fallback_source, "status": e.status} for e in evidence
    ]}


@router.get("/evidence/query")
def query_evidence(q: str = "Strait of Hormuz disruption response") -> dict:
    return get_index().answer(q).to_dict()


# --- Agents / Orchestration (§7) ---

@router.post("/agents/run", response_model=sc.OrchestrationResult)
async def run_agents(req: sc.ScenarioRequest, db: Session = Depends(get_session)) -> dict:
    signals = _latest_signals()
    result = await Orchestrator(get_bus()).run(
        db, severity=req.severity, duration=req.duration,
        scenario_type=req.scenario_type, signals=signals, actor="orchestrator",
    )
    metrics.observe_orchestration()
    return result


@router.get("/agents/roster")
def agents_roster() -> dict:
    from ..agents.workers import ROSTER
    return {"agents": [a.name for a in ROSTER]}


# --- Brief (§7) ---

@router.post("/brief", response_model=sc.BriefOut)
async def get_brief(req: sc.ScenarioRequest, db: Session = Depends(get_session)) -> sc.BriefOut:
    result = await Orchestrator(get_bus()).run(
        db, severity=req.severity, duration=req.duration,
        scenario_type=req.scenario_type, signals=_latest_signals(), actor="briefing",
    )
    audit_svc.log_audit(db, actor="briefing", action="brief_generated",
                        message="Executive crisis response brief generated with current evidence set.")
    return sc.BriefOut(**result["brief"])


# --- Recommendations & approval (governance) ---

@router.get("/recommendations")
def list_recommendations(db: Session = Depends(get_session)) -> dict:
    recs = db.scalars(select(m.Recommendation).order_by(m.Recommendation.id.desc()).limit(50)).all()
    return {"recommendations": [
        {"id": r.id, "text": r.text, "confidence": r.confidence,
         "requires_approval": r.requires_approval, "approved": r.approved,
         "approved_by": r.approved_by} for r in recs
    ]}


@router.post("/recommendations/{rec_id}/approve")
def approve_recommendation(rec_id: int, db: Session = Depends(get_session),
                           user: m.User = Depends(require_role("approver"))) -> dict:
    rec = db.get(m.Recommendation, rec_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    rec.approved = True
    rec.approved_by = user.username
    db.commit()
    audit_svc.log_audit(db, actor=user.username, action="recommendation_approved",
                        message=f"Approved recommendation #{rec_id}: {rec.text[:80]}")
    return {"id": rec.id, "approved": True, "approved_by": user.username}


# --- Audit (governance) ---

@router.get("/audit", response_model=list[sc.AuditEntryOut])
def get_audit(db: Session = Depends(get_session)) -> list[m.AuditEntry]:
    return audit_svc.recent_audit(db)


@router.post("/audit", response_model=sc.AuditEntryOut)
def add_audit(body: sc.AuditCreate, db: Session = Depends(get_session),
              user: m.User = Depends(get_current_user)) -> m.AuditEntry:
    return audit_svc.log_audit(db, actor=user.username, action=body.action, message=body.message)


# --- Ingestion ---

@router.get("/ingestion/status")
def ingestion_status() -> dict:
    from ..runtime import get_scheduler
    sched = get_scheduler()
    return {"enabled": sched is not None,
            "tick": sched.tick if sched else 0,
            "last_signals": sched.last_signals if sched else []}


@router.post("/ingestion/poll")
async def ingestion_poll(user: m.User = Depends(require_role("analyst"))) -> dict:
    from ..runtime import get_scheduler
    sched = get_scheduler()
    if sched is None:
        raise HTTPException(status_code=503, detail="Ingestion scheduler not running")
    signals = await sched.run_once()
    return {"polled": len(signals), "signals": signals}


def _latest_signals() -> list[dict]:
    from ..runtime import get_scheduler
    sched = get_scheduler()
    return sched.last_signals if sched else []
