"""Reserve engine — drawdown parity with app.js renderReserveChart + forecasts."""
from backend.app.services import reserve as rv


def test_drawdown_monotonic_non_increasing():
    p = rv.plan(release_rate=1.1, duration=14)
    remaining = [d.remaining_mb for d in p.schedule]
    assert remaining == sorted(remaining, reverse=True)


def test_schedule_matches_appjs_formula():
    rate, inv = 1.1, 9.8
    p = rv.plan(release_rate=rate, duration=14)
    for i, day in enumerate(p.schedule):
        expected = max(inv - rate * (i + 1), 0.0)
        assert day.remaining_mb == round(expected, 1)


def test_schedule_capped_at_14_rows():
    p = rv.plan(release_rate=1.1, duration=30)
    assert len(p.schedule) == 14


def test_coverage_and_exhaustion():
    p = rv.plan(release_rate=1.1, duration=14)
    assert p.coverage_days == 8            # floor(9.8 / 1.1) = 8 full days of cover
    assert p.exhaustion_day == 9           # runs dry during day 9 (9.8 - 1.1*9 < 0)


def test_emergency_warning_when_exhausts_in_window():
    p = rv.plan(release_rate=1.45, duration=14)  # exhausts ~day 6
    assert p.emergency_warning is not None
    assert p.refill_recommendation
