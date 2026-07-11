"""The seven domain agents (plan.md §7).

Each wraps a deterministic engine and/or the LLM/RAG layer, and returns a structured
recommendation. None of them execute actions — they only advise.
"""
from __future__ import annotations

from ..services import procurement, reserve, risk_intelligence, scenario_engine
from ..services.rag import get_index
from .base import Agent, AgentResult


class NewsIntelligenceAgent(Agent):
    name = "News Intelligence Agent"

    def run(self, context: dict) -> AgentResult:
        signals = [s for s in context.get("signals", []) if s.get("kind") in ("news", "sanctions")]
        entities: dict[str, set] = {}
        for s in signals:
            for key, vals in s.get("entities", {}).items():
                entities.setdefault(key, set()).update(vals)
        merged = {k: sorted(v) for k, v in entities.items()}
        headline = signals[0]["note"] if signals else "No new geopolitical signal"
        return AgentResult(
            self.name,
            f"Extracted {sum(len(v) for v in merged.values())} entities from {len(signals)} signals.",
            {"entities": merged, "headline": headline},
        )


class MaritimeRiskAgent(Agent):
    name = "Maritime Risk Agent"

    def run(self, context: dict) -> AgentResult:
        sigs = [s for s in context.get("signals", []) if s.get("kind") in ("ais", "port")]
        queue = max((s.get("metrics", {}).get("queue_length", 0) for s in sigs), default=0)
        chokepoint_risk = context.get("chokepoint_risk", 86.0)
        return AgentResult(
            self.name,
            f"Corridor congestion elevated (queue {queue}); chokepoint risk {chokepoint_risk:.0f}/100.",
            {"queue_length": queue, "chokepoint_risk": chokepoint_risk},
        )


class CommodityAgent(Agent):
    name = "Commodity Agent"

    def run(self, context: dict) -> AgentResult:
        prices = [s for s in context.get("signals", []) if s.get("kind") == "price"]
        brent = prices[0].get("metrics", {}).get("brent") if prices else None
        breached = any(s.get("metrics", {}).get("threshold_breached") for s in prices)
        note = f"Brent ${brent}/bbl" if brent else "Price feed nominal"
        return AgentResult(
            self.name,
            f"{note}{' — volatility threshold breached' if breached else ''}.",
            {"brent": brent, "threshold_breached": breached},
        )


class RiskAgent(Agent):
    """Fuses signals into the explainable risk alert (Risk Intelligence Layer, §1)."""
    name = "Risk Intelligence"

    def run(self, context: dict) -> AgentResult:
        alert = risk_intelligence.score_alert(
            chokepoint_risk=context.get("chokepoint_risk", 86.0),
            evidence=context.get("evidence", []),
            affected_import_share=context.get("affected_import_share", 43.0),
        )
        context["risk_alert"] = alert  # share downstream
        return AgentResult(
            self.name,
            f"Risk {alert.risk_score:.0f}/100 on {alert.affected_corridor} "
            f"(confidence {alert.confidence:.0%}).",
            alert.to_dict(),
        )


class ScenarioAgent(Agent):
    name = "Scenario Agent"

    def run(self, context: dict) -> AgentResult:
        result = scenario_engine.run(
            severity=context.get("severity", 62),
            duration=context.get("duration", 14),
            scenario_type=context.get("scenario_type", "hormuz_partial"),
        )
        context["scenario"] = result
        return AgentResult(
            self.name,
            f"{result.duration}-day case: supply gap {result.supply_gap_mb:.1f} mb, "
            f"price +{result.price_impact_pct}%, urgency {result.urgency}.",
            result.to_dict(),
        )


class ProcurementAgent(Agent):
    name = "Procurement Agent"

    def run(self, context: dict) -> AgentResult:
        options = procurement.rank(context.get("suppliers"))
        context["procurement"] = options
        top = options[0]
        return AgentResult(
            self.name,
            f"Top alternate: {top.route} (score {top.score}). {top.recommendation}.",
            {"options": [o.to_dict() for o in options]},
        )


class SPRAgent(Agent):
    name = "SPR Agent"

    def run(self, context: dict) -> AgentResult:
        scenario = context.get("scenario")
        rate = scenario.release_rate_mbd if scenario else 1.1
        duration = context.get("duration", 14)
        plan = reserve.plan(release_rate=rate, duration=duration)
        context["reserve"] = plan
        return AgentResult(
            self.name,
            f"Release {plan.release_rate_mbd} mb/day; coverage {plan.coverage_days} days"
            + (f"; exhausts day {plan.exhaustion_day}." if plan.exhaustion_day else "."),
            plan.to_dict(),
        )


class BriefingAgent(Agent):
    """Generates the executive crisis brief, grounded in retrieved evidence (§6 + §7)."""
    name = "Briefing Agent"

    def run(self, context: dict) -> AgentResult:
        from .briefing import generate_brief

        brief = generate_brief(context)
        context["brief"] = brief
        # Attach a grounded RAG answer for the evidence panel.
        grounded = get_index().answer(
            "How should India respond to a Strait of Hormuz disruption?"
        )
        return AgentResult(
            self.name,
            f"Executive brief generated ({brief['generated_by']}).",
            {"brief": brief, "grounded": grounded.to_dict()},
        )


# Ordered agent roster (plan §7 "Recommended Agents").
ROSTER = [
    NewsIntelligenceAgent(),
    MaritimeRiskAgent(),
    CommodityAgent(),
    RiskAgent(),
    ScenarioAgent(),
    ProcurementAgent(),
    SPRAgent(),
    BriefingAgent(),
]
