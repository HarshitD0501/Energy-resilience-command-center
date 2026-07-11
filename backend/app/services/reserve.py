"""Strategic Reserve Optimization Engine (plan.md §5).

Ports app.js `renderReserveChart` (day-by-day remaining inventory) and adds the plan
§5 outputs: reserve-exhaustion forecast, emergency-threshold warning, and a refill
recommendation. The release rate is taken from the scenario engine so the reserve
plan and scenario stay consistent.
"""
from __future__ import annotations

from dataclasses import dataclass, field

RESERVE_INVENTORY = 9.8            # state.reserveInventory
EMERGENCY_FLOOR_PCT = 20.0         # warn once remaining dips below this share


@dataclass
class ReserveDay:
    day: int
    remaining_mb: float
    percent: float

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class ReservePlanOut:
    release_rate_mbd: float
    coverage_days: int
    exhaustion_day: int | None
    emergency_warning: str | None
    refill_recommendation: str
    schedule: list[ReserveDay] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = self.__dict__.copy()
        d["schedule"] = [s.to_dict() for s in self.schedule]
        return d


def plan(
    release_rate: float,
    duration: int,
    *,
    inventory: float = RESERVE_INVENTORY,
) -> ReservePlanOut:
    """Build the drawdown schedule and derived reserve guidance."""
    schedule: list[ReserveDay] = []
    exhaustion_day: int | None = None

    # Port of renderReserveChart: remaining = max(inventory - rate*(i+1), 0), capped at 14 rows.
    for i in range(min(duration, 14)):
        remaining = max(inventory - release_rate * (i + 1), 0.0)
        percent = max((remaining / inventory) * 100, 0.0)
        schedule.append(ReserveDay(day=i + 1, remaining_mb=round(remaining, 1), percent=round(percent, 1)))
        if exhaustion_day is None and remaining <= 0.0:
            exhaustion_day = i + 1

    # True exhaustion day may fall beyond the 14-row chart window.
    if exhaustion_day is None:
        full = inventory / release_rate if release_rate > 0 else float("inf")
        exhaustion_day = int(full) if full != float("inf") else None

    coverage = max(int(inventory // release_rate), 1) if release_rate > 0 else duration

    emergency_warning = None
    if exhaustion_day is not None and exhaustion_day <= duration:
        emergency_warning = (
            f"Reserve exhausts on day {exhaustion_day}, before the {duration}-day window closes. "
            f"Escalate alternate-cargo scheduling and consider rationed release."
        )
    elif coverage <= 6:
        emergency_warning = (
            f"Reserve covers only {coverage} days at the recommended release rate — "
            f"monitor the {EMERGENCY_FLOOR_PCT:.0f}% emergency floor."
        )

    days_to_refill = max(duration - coverage, 0)
    refill_recommendation = (
        f"Begin replenishment planning now; schedule refill cargoes to arrive within "
        f"~{coverage + int(release_rate * 4)} days. Replace ~{round(release_rate * duration, 1)} mb "
        f"drawn over the window once corridor risk subsides."
        if days_to_refill == 0 else
        f"Hold refill until day {coverage}; pre-position ~{round(release_rate * duration, 1)} mb of "
        f"replacement cargoes to backfill the drawdown."
    )

    return ReservePlanOut(
        release_rate_mbd=round(release_rate, 2),
        coverage_days=coverage,
        exhaustion_day=exhaustion_day,
        emergency_warning=emergency_warning,
        refill_recommendation=refill_recommendation,
        schedule=schedule,
    )
