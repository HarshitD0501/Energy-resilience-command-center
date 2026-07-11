"""Procurement Optimization Engine (plan.md §4).

Ranks alternate supplier routes when the incumbent corridor is at risk. The ranking
score is a direct port of app.js `renderProcurement`:

    score = compatibility - delay*2 - premium - risk*0.45

which is exactly the plan §4 optimization objective (minimize shortfall proxy +
premium + delay + route risk). Each option gets a generated one-line explanation
(plan §4 "explanation for ranking").
"""
from __future__ import annotations

from dataclasses import dataclass

# The four alternate routes as modeled in app.js state.suppliers.
DEFAULT_SUPPLIERS = [
    {"route": "West Africa via Cape of Good Hope", "compatibility": 87, "delay": 5,
     "premium": 8.2, "risk": 31, "recommendation": "Approve spot tender shortlist"},
    {"route": "Russia Far East via Pacific corridor", "compatibility": 78, "delay": 7,
     "premium": 6.6, "risk": 44, "recommendation": "Use for coastal refinery blend"},
    {"route": "US Gulf via Atlantic route", "compatibility": 72, "delay": 9,
     "premium": 11.4, "risk": 29, "recommendation": "Reserve as secondary option"},
    {"route": "Latin America via Atlantic route", "compatibility": 69, "delay": 10,
     "premium": 10.1, "risk": 35, "recommendation": "Run refinery assay review"},
]


@dataclass
class RankedOption:
    rank: int
    route: str
    compatibility: int
    delay_days: int
    premium_pct: float
    risk: int
    score: float
    recommendation: str
    explanation: str

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def score_of(supplier: dict) -> float:
    """Port of the ranking expression in app.js renderProcurement."""
    return (
        supplier["compatibility"]
        - supplier["delay"] * 2
        - supplier["premium"]
        - supplier["risk"] * 0.45
    )


def _explain(s: dict, rank: int) -> str:
    strengths, cautions = [], []
    if s["compatibility"] >= 80:
        strengths.append("high crude-grade compatibility")
    if s["risk"] <= 32:
        strengths.append("low route risk")
    if s["delay"] <= 6:
        strengths.append("short transit delay")
    if s["premium"] >= 10:
        cautions.append(f"elevated cost premium (+{s['premium']}%)")
    if s["delay"] >= 9:
        cautions.append(f"longer transit ({s['delay']} days)")
    if s["risk"] >= 40:
        cautions.append("higher corridor risk")

    lead = "Top-ranked" if rank == 1 else f"Ranked #{rank}"
    body = ", ".join(strengths) if strengths else "balanced trade-offs"
    tail = f"; watch {', '.join(cautions)}" if cautions else ""
    return f"{lead}: {body}{tail}."


def rank(suppliers: list[dict] | None = None) -> list[RankedOption]:
    """Return suppliers ranked best-first (stable, deterministic)."""
    data = suppliers if suppliers is not None else DEFAULT_SUPPLIERS
    ordered = sorted(data, key=score_of, reverse=True)
    out: list[RankedOption] = []
    for idx, s in enumerate(ordered):
        out.append(RankedOption(
            rank=idx + 1,
            route=s["route"],
            compatibility=s["compatibility"],
            delay_days=s["delay"],
            premium_pct=s["premium"],
            risk=s["risk"],
            score=round(score_of(s), 2),
            recommendation=s["recommendation"],
            explanation=_explain(s, idx + 1),
        ))
    return out
