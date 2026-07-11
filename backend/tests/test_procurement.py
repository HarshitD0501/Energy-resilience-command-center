"""Procurement engine — ranking parity with app.js renderProcurement."""
from backend.app.services import procurement as pr


def test_west_africa_ranks_first():
    ranked = pr.rank()
    assert ranked[0].route.startswith("West Africa")
    assert ranked[0].rank == 1


def test_ranking_is_descending_by_score():
    ranked = pr.rank()
    scores = [o.score for o in ranked]
    assert scores == sorted(scores, reverse=True)


def test_score_formula_matches_appjs():
    s = {"compatibility": 87, "delay": 5, "premium": 8.2, "risk": 31}
    # 87 - 10 - 8.2 - 13.95 = 54.85
    assert pr.score_of(s) == 87 - 5 * 2 - 8.2 - 31 * 0.45


def test_every_option_has_explanation():
    for o in pr.rank():
        assert o.explanation
        assert o.route in o.explanation or o.explanation.startswith(("Top-ranked", "Ranked"))


def test_full_order_stable():
    routes = [o.route.split(" via")[0] for o in pr.rank()]
    assert routes == ["West Africa", "Russia Far East", "US Gulf", "Latin America"]
