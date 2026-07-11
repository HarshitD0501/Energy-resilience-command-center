"""Scenario engine — formula parity with app.js calculateScenario."""
import math

import pytest

from backend.app.services import scenario_engine as se


def _reference(severity, duration):
    """Independent re-implementation of the app.js formula for cross-checking."""
    dd = 5.1 * (43 / 100) * (severity / 100)
    gap = dd * duration * 0.82
    rate = min(1.1 + (severity - 62) / 100, 1.45)
    cov = max(math.floor(9.8 / rate), 1)
    price = math.floor(7 + severity * 0.24 + duration * 0.18 + 0.5)
    conf = math.floor(82 - severity * 0.09 + 4 * 1.4 + 0.5)
    return gap, rate, cov, price, conf


def test_default_parity():
    """Severity 62 / duration 14 must match the values the dashboard computes today."""
    r = se.run(62, 14)
    assert r.release_rate_mbd == pytest.approx(1.1)
    assert r.coverage_days == 8
    assert r.price_impact_pct == 24
    assert r.confidence_pct == 82
    gap, rate, cov, price, conf = _reference(62, 14)
    assert r.supply_gap_mb == pytest.approx(gap)
    assert r.release_rate_mbd == pytest.approx(rate)
    assert r.coverage_days == cov
    assert r.price_impact_pct == price
    assert r.confidence_pct == conf


@pytest.mark.parametrize("severity", [30, 45, 62, 75, 90])
@pytest.mark.parametrize("duration", [7, 14, 30])
def test_parity_across_grid(severity, duration):
    r = se.run(severity, duration)
    gap, rate, cov, price, conf = _reference(severity, duration)
    assert r.supply_gap_mb == pytest.approx(gap)
    assert r.release_rate_mbd == pytest.approx(rate)
    assert r.coverage_days == cov
    assert r.price_impact_pct == price
    assert r.confidence_pct == conf


def test_release_rate_capped():
    r = se.run(90, 14)  # 1.1 + (90-62)/100 = 1.38
    assert r.release_rate_mbd == pytest.approx(1.38)
    # Effective severity is capped at 90, so even full-closure stays at 1.38 and the
    # defensive 1.45 ceiling is never exceeded (matches app.js behavior).
    rf = se.run(90, 14, "hormuz_full")
    assert rf.release_rate_mbd == pytest.approx(1.38)
    assert rf.release_rate_mbd <= 1.45


def test_extended_outputs_present_and_bounded():
    r = se.run(62, 14)
    assert 0 <= r.refinery_run_rate_impact_pct <= 100
    assert r.route_delay_days > 0
    assert 0 <= r.reserve_pressure_pct <= 100
    assert r.economic_impact_usd_bn_high >= r.economic_impact_usd_bn_low > 0
    assert r.urgency in {"elevated", "high", "critical"}
    assert len(r.assumptions) >= 4


def test_js_round_half_up():
    assert se.js_round(24.4) == 24
    assert se.js_round(24.5) == 25
    assert se.js_round(-0.5) == 0  # JS Math.round(-0.5) === 0 (toward +Infinity)
