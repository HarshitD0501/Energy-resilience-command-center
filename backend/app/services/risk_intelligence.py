"""Risk Intelligence Layer (plan.md §1).

Scores risk by corridor / chokepoint / route / supplier from ingested signals and
produces an explainable, evidence-backed alert matching the plan §1 example JSON.

Entity extraction from free-text news is available via `extract_entities` (regex
baseline; the agents layer can upgrade it with an LLM call), but the quantitative
risk score is deterministic and auditable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Known entities for the lightweight extractor (upgraded by the News agent via LLM).
_CHOKEPOINTS = ["Strait of Hormuz", "Hormuz", "Red Sea", "Bab-el-Mandeb", "Suez", "Malacca"]
_COMMODITIES = ["Brent", "WTI", "Dubai", "crude", "oil"]
_COUNTRIES = ["Iran", "Iraq", "Saudi", "UAE", "Russia", "Nigeria", "Angola", "India", "US"]


@dataclass
class RiskAlert:
    event_type: str
    title: str
    affected_corridor: str
    risk_score: float
    confidence: float
    affected_import_share: float
    recommended_action: str
    evidence: list[dict] = field(default_factory=list)
    components: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def extract_entities(text: str) -> dict[str, list[str]]:
    """Regex baseline entity extraction (chokepoints, commodities, countries)."""
    found = {"chokepoints": [], "commodities": [], "countries": []}
    for name in _CHOKEPOINTS:
        if re.search(rf"\b{re.escape(name)}\b", text, re.IGNORECASE):
            found["chokepoints"].append(name)
    for name in _COMMODITIES:
        if re.search(rf"\b{re.escape(name)}\b", text, re.IGNORECASE):
            found["commodities"].append(name)
    for name in _COUNTRIES:
        if re.search(rf"\b{re.escape(name)}\b", text, re.IGNORECASE):
            found["countries"].append(name)
    return {k: sorted(set(v)) for k, v in found.items()}


def route_risk(chokepoint_risk: float, maritime_risk: float, port_risk: float,
               supplier_risk: float) -> float:
    """Plan §3: Route Risk = Chokepoint + Maritime + Port + Supplier (weighted, 0..100)."""
    raw = 0.4 * chokepoint_risk + 0.3 * maritime_risk + 0.15 * port_risk + 0.15 * supplier_risk
    return round(min(raw, 100.0), 1)


def score_alert(
    *,
    chokepoint_risk: float = 86.0,
    evidence: list[dict] | None = None,
    affected_import_share: float = 43.0,
    corridor: str = "Strait of Hormuz",
) -> RiskAlert:
    """Assemble the current explainable risk alert (plan §1 example output)."""
    evidence = evidence or []

    # Confidence is driven by evidence coverage and average source reliability.
    if evidence:
        avg_reliability = sum(e.get("reliability", 0.8) for e in evidence) / len(evidence)
    else:
        avg_reliability = 0.75
    coverage_factor = min(len(evidence) / 4.0, 1.0)
    confidence = round(0.55 * avg_reliability + 0.45 * coverage_factor, 2)

    # Blend chokepoint risk with corroborating evidence strength for the headline score.
    evidence_boost = min(len(evidence) * 1.5, 6.0)
    risk_score = round(min(chokepoint_risk + evidence_boost * avg_reliability, 100.0), 0)

    return RiskAlert(
        event_type="hormuz_disruption",
        title="Hormuz maritime escalation",
        affected_corridor=corridor,
        risk_score=risk_score,
        confidence=confidence,
        affected_import_share=affected_import_share,
        recommended_action="Run 7/14/30 day disruption scenarios",
        evidence=evidence,
        components={
            "chokepoint_risk": chokepoint_risk,
            "avg_reliability": round(avg_reliability, 3),
            "evidence_count": len(evidence),
        },
    )
