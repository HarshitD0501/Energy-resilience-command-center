"""Scenario Simulation Engine (plan.md §3).

Ports app.js `calculateScenario` **exactly** (formula parity is unit-tested), then
extends the result with the full set of plan §3 outputs: refinery run-rate impact,
route delay, reserve pressure, economic-impact range, urgency, and explicit
assumptions.

Parity note: JavaScript's `Math.round` rounds half **up** (toward +Infinity), whereas
Python's built-in `round` uses banker's rounding. We replicate the JS behavior so the
dashboard shows identical integers.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# Seed constants that live in app.js `state` today (also persisted via seed.py).
BASE_DAILY_DEMAND = 5.1        # state.baseDailyDemand (mb/day)
AFFECTED_IMPORT_SHARE = 43.0   # state.affectedImportShare (%)
RESERVE_INVENTORY = 9.8        # state.reserveInventory (mb)
EVIDENCE_COUNT = 4             # state.evidence.length

# Scenario presets multiply the raw severity to model different disruption archetypes.
SCENARIO_PROFILES = {
    "hormuz_partial": {"severity_mult": 1.00, "label": "Strait of Hormuz partial closure"},
    "hormuz_full": {"severity_mult": 1.30, "label": "Strait of Hormuz full closure"},
    "red_sea": {"severity_mult": 0.85, "label": "Red Sea shipping disruption"},
    "opec_cut": {"severity_mult": 1.10, "label": "OPEC+ emergency supply cut"},
    "sanctions": {"severity_mult": 0.95, "label": "Supplier country sanctions"},
    "tanker_shortage": {"severity_mult": 0.80, "label": "Tanker availability shock"},
    "port_congestion": {"severity_mult": 0.70, "label": "Indian port congestion"},
    "refinery_outage": {"severity_mult": 0.90, "label": "Major refinery outage"},
    "price_shock": {"severity_mult": 1.05, "label": "Crude price shock"},
}


def js_round(value: float) -> int:
    """Replicate JavaScript Math.round (round half toward +Infinity)."""
    return int(math.floor(value + 0.5))


@dataclass
class ScenarioOutput:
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

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def run(
    severity: int = 62,
    duration: int = 14,
    scenario_type: str = "hormuz_partial",
    *,
    base_daily_demand: float = BASE_DAILY_DEMAND,
    affected_import_share: float = AFFECTED_IMPORT_SHARE,
    reserve_inventory: float = RESERVE_INVENTORY,
    evidence_count: int = EVIDENCE_COUNT,
) -> ScenarioOutput:
    """Run a disruption scenario.

    The core four outputs (supply_gap, release_rate, coverage, price_impact,
    confidence) are byte-for-byte ports of app.js so the UI is unchanged for the
    default hormuz_partial profile (severity_mult = 1.0).
    """
    profile = SCENARIO_PROFILES.get(scenario_type, SCENARIO_PROFILES["hormuz_partial"])
    eff_severity = min(90.0, severity * profile["severity_mult"])

    # --- Exact port of calculateScenario (app.js) ---
    disrupted_demand = base_daily_demand * (affected_import_share / 100) * (eff_severity / 100)
    supply_gap = disrupted_demand * duration * 0.82
    release_rate = min(1.1 + (eff_severity - 62) / 100, 1.45)
    coverage = max(math.floor(reserve_inventory / release_rate), 1)
    price_impact = js_round(7 + eff_severity * 0.24 + duration * 0.18)
    confidence = js_round(82 - eff_severity * 0.09 + evidence_count * 1.4)

    # --- Plan §3 additional outputs ---
    refinery_run_rate_impact = round(min(affected_import_share * (eff_severity / 100), 100.0), 1)
    route_delay = round(2 + eff_severity * 0.05 + (duration / 14) * 1.5, 1)
    reserve_pressure = round(min(release_rate / (reserve_inventory / max(duration, 1)) * 100, 100.0), 1)
    # Economic impact: supply gap valued at a stressed price band ($ per barrel, mb -> $bn).
    econ_low = round(supply_gap * (80 + price_impact) / 1000, 2)
    econ_high = round(supply_gap * (95 + price_impact) / 1000, 2)

    if eff_severity >= 75 or supply_gap >= 12:
        urgency = "critical"
    elif eff_severity >= 55:
        urgency = "high"
    else:
        urgency = "elevated"

    assumptions = [
        f"{affected_import_share:.0f}% of monitored crude flow transits the affected corridor.",
        f"Disruption holds for the full {duration}-day window at severity {int(eff_severity)}.",
        "82% of the theoretical shortfall materializes after near-term buffers (in-transit cargo, blending).",
        f"SPR can sustain up to {1.45:.2f} mb/day of controlled release.",
        "Alternate-route cargoes are schedulable within the modeled transit delay.",
    ]

    return ScenarioOutput(
        scenario_type=scenario_type,
        severity=severity,
        duration=duration,
        supply_gap_mb=supply_gap,
        release_rate_mbd=release_rate,
        coverage_days=coverage,
        price_impact_pct=price_impact,
        confidence_pct=confidence,
        refinery_run_rate_impact_pct=refinery_run_rate_impact,
        route_delay_days=route_delay,
        reserve_pressure_pct=reserve_pressure,
        economic_impact_usd_bn_low=econ_low,
        economic_impact_usd_bn_high=econ_high,
        urgency=urgency,
        assumptions=assumptions,
    )
