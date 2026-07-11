"""RAG retrieval + multi-agent orchestration tests.

LLM calls degrade to deterministic fallbacks in the test environment, so these assert
the grounded/structured behavior that must hold regardless of LLM availability.
"""
import asyncio

import pytest

from backend.app.db.seed import init_and_seed
from backend.app.db.session import SessionLocal
from backend.app.services.rag import get_index


@pytest.fixture(scope="module", autouse=True)
def _seeded():
    init_and_seed()


def test_rag_retrieves_relevant_doc():
    ans = get_index().answer("How should the strategic reserve be drawn down?")
    assert ans.citations
    # SPR policy doc should be the top citation for this query.
    assert any("spr" in c.doc for c in ans.citations)
    assert ans.grounded_by in {"llm", "extractive"}
    assert ans.answer


def test_rag_hormuz_query_cites_chokepoint():
    ans = get_index().answer("What is the risk at the Strait of Hormuz chokepoint?")
    assert any("hormuz" in c.doc for c in ans.citations)


def test_orchestrator_full_workflow():
    from backend.app.agents import Orchestrator

    db = SessionLocal()
    try:
        result = asyncio.run(Orchestrator().run(db, severity=62, duration=14))
    finally:
        db.close()

    # All 8 agents ran.
    assert len(result["agent_runs"]) == 8
    # Scenario parity flows through the orchestrator.
    assert result["scenario"]["coverage_days"] == 8
    assert result["scenario"]["price_impact_pct"] == 24
    # Procurement ranked, West Africa first.
    assert result["procurement"][0]["route"].startswith("West Africa")
    # Governance: human approval required, 5 actions queued.
    assert result["human_approval_required"] is True
    assert len(result["actions"]) == 5
    assert "human approval" in result["actions"][-1].lower()
    # Brief present and marked for approval.
    assert result["brief"]["human_approval_required"] is True
    assert "Crisis Response Brief" in result["brief"]["text"] or result["brief"]["generated_by"] == "llm"


def test_recommendations_persisted_pending_approval():
    from sqlalchemy import select
    from backend.app.domain import models as m

    db = SessionLocal()
    try:
        recs = db.scalars(select(m.Recommendation)).all()
        assert recs
        # Governance invariant: every orchestrator recommendation requires human
        # approval. (The `approved` flag may later flip via the approval endpoint,
        # so we assert the durable invariant, not the transient state.)
        assert all(r.requires_approval for r in recs)
        # A freshly created batch must start unapproved.
        newest = db.scalars(
            select(m.Recommendation).order_by(m.Recommendation.id.desc()).limit(5)
        ).all()
        assert any(not r.approved for r in newest)
    finally:
        db.close()
