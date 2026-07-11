"""Seed the India crude-import network.

Every value here is the real data currently hardcoded in app.js / index.html, now
promoted to a persisted single source of truth. Canvas coordinates (x/y) mirror the
node positions in app.js `drawMap` so the digital-twin map renders identically.
Lat/lon are the true geographic coordinates for the same locations.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth.security import hash_password
from ..domain import models as m


# Canvas node coordinates from app.js drawMap (width 1200 x height 560).
CANVAS_NODES = {
    "hormuz": (698, 270),
    "gulf": (618, 244),
    "mumbai": (866, 326),
    "jamnagar": (842, 282),
    "mangalore": (878, 380),
    "africa": (430, 368),
    "cape": (564, 470),
}


def _empty(db: Session) -> bool:
    return db.scalar(select(m.Supplier).limit(1)) is None


def seed(db: Session, *, force: bool = False) -> None:
    """Populate reference data. Idempotent: skips if already seeded unless force."""
    if force:
        for model in (
            m.ProcurementContract, m.Tanker, m.Pipeline, m.Route, m.Refinery, m.Port,
            m.Chokepoint, m.StrategicReserve, m.Supplier, m.CrudeGrade, m.RiskEvent,
            m.Evidence, m.ScenarioRun, m.Recommendation, m.AuditEntry, m.User,
        ):
            db.query(model).delete()
        db.commit()
    elif not _empty(db):
        return

    # --- Crude grades ---
    grades = {
        "bonny_light": m.CrudeGrade(id="bonny_light", name="Bonny Light", api_gravity=35.4, sulphur_pct=0.15),
        "basrah": m.CrudeGrade(id="basrah", name="Basrah Medium", api_gravity=30.2, sulphur_pct=2.9),
        "urals": m.CrudeGrade(id="urals", name="Urals", api_gravity=31.7, sulphur_pct=1.35),
        "wti_midland": m.CrudeGrade(id="wti_midland", name="WTI Midland", api_gravity=42.0, sulphur_pct=0.2),
        "castilla": m.CrudeGrade(id="castilla", name="Castilla Blend", api_gravity=18.8, sulphur_pct=1.95),
    }
    db.add_all(grades.values())

    # --- Chokepoint (Hormuz) ---
    hormuz = m.Chokepoint(id="hormuz", name="Strait of Hormuz", lat=26.57, lon=56.25, base_risk=86.0)
    db.add(hormuz)

    # --- Ports ---
    mumbai = m.Port(id="mumbai", name="Mumbai port", country="India", lat=18.95, lon=72.83,
                    capacity_mbd=2.2, congestion=0.28)
    db.add(mumbai)

    # --- Refineries (Jamnagar, Mangalore from index.html) ---
    jamnagar = m.Refinery(id="jamnagar", name="Jamnagar refinery", port_id="mumbai",
                          lat=22.47, lon=70.06, demand_mbd=1.4, coastal=True, alternate_flexibility=0.65,
                          accepted_grades=[grades["basrah"], grades["urals"], grades["bonny_light"]])
    mangalore = m.Refinery(id="mangalore", name="Mangalore refinery", port_id="mumbai",
                           lat=12.91, lon=74.86, demand_mbd=0.9, coastal=True, alternate_flexibility=0.4,
                           accepted_grades=[grades["basrah"], grades["castilla"]])
    db.add_all([jamnagar, mangalore])

    # --- Suppliers (the 4 alternate routes from app.js state.suppliers) ---
    suppliers = [
        m.Supplier(id="west_africa", name="West Africa", country="Nigeria/Angola", company="Regional NOCs",
                   reliability=0.86, lat=6.45, lon=3.39, grades=[grades["bonny_light"]]),
        m.Supplier(id="russia_fe", name="Russia Far East", country="Russia", company="Pacific consortium",
                   reliability=0.74, lat=42.82, lon=131.99, grades=[grades["urals"]]),
        m.Supplier(id="us_gulf", name="US Gulf", country="United States", company="US shippers",
                   reliability=0.9, lat=29.3, lon=-94.79, grades=[grades["wti_midland"]]),
        m.Supplier(id="latam", name="Latin America", country="Colombia/Brazil", company="Regional producers",
                   reliability=0.79, lat=10.4, lon=-75.5, grades=[grades["castilla"]]),
        # The at-risk incumbent corridor (Persian Gulf) for completeness.
        m.Supplier(id="persian_gulf", name="Persian Gulf", country="Gulf producers", company="Gulf NOCs",
                   reliability=0.82, lat=26.0, lon=52.0, grades=[grades["basrah"]]),
    ]
    db.add_all(suppliers)

    # --- Routes (mirror app.js drawRoute waypoints; risk-weighted) ---
    routes = [
        m.Route(id="gulf_hormuz_jamnagar", name="Persian Gulf via Hormuz to Jamnagar",
                origin="persian_gulf", destination="jamnagar", distance_nm=1350, base_transit_days=6,
                maritime_risk=72, waypoints=[[26.0, 52.0], [26.57, 56.25], [22.47, 70.06]],
                chokepoints=[hormuz]),
        m.Route(id="gulf_hormuz_mumbai", name="Persian Gulf via Hormuz to Mumbai",
                origin="persian_gulf", destination="mumbai", distance_nm=1400, base_transit_days=6,
                maritime_risk=70, waypoints=[[26.0, 52.0], [26.57, 56.25], [18.95, 72.83]],
                chokepoints=[hormuz]),
        m.Route(id="wafrica_cape_mangalore", name="West Africa via Cape of Good Hope",
                origin="west_africa", destination="mangalore", distance_nm=6900, base_transit_days=5,
                maritime_risk=31, waypoints=[[6.45, 3.39], [-34.36, 18.47], [12.91, 74.86]]),
        m.Route(id="wafrica_cape_mumbai", name="West Africa via Cape to Mumbai",
                origin="west_africa", destination="mumbai", distance_nm=7000, base_transit_days=5,
                maritime_risk=33, waypoints=[[6.45, 3.39], [-34.36, 18.47], [18.95, 72.83]]),
    ]
    db.add_all(routes)

    # --- Tankers, pipelines, contracts ---
    db.add_all([
        m.Tanker(id="vlcc_1", name="VLCC Aurora", capacity_mb=2.0, route_id="gulf_hormuz_jamnagar", available=True),
        m.Tanker(id="vlcc_2", name="VLCC Meridian", capacity_mb=2.0, route_id="wafrica_cape_mangalore", available=True),
        m.Tanker(id="suez_1", name="Suezmax Orion", capacity_mb=1.0, route_id="gulf_hormuz_mumbai", available=False),
    ])
    db.add(m.Pipeline(id="mundra_line", name="Mundra-Jamnagar link", capacity_mbd=0.6,
                      from_id="mumbai", to_id="jamnagar"))
    db.add(m.ProcurementContract(id="c_gulf", supplier_id="persian_gulf", volume_mbd=2.0, active=True))

    # --- Strategic reserve (state.reserveInventory = 9.8 mb) ---
    db.add(m.StrategicReserve(id="india_spr", name="India Strategic Petroleum Reserve",
                              inventory_mb=9.8, max_daily_release_mb=1.45, refill_cost_per_mb=1.0))

    # --- Current risk event (state.riskScore = 86) ---
    db.add(m.RiskEvent(
        event_type="hormuz_disruption",
        title="Hormuz maritime escalation",
        affected_corridor="Strait of Hormuz",
        risk_score=86, confidence=0.81, affected_import_share=43.0,
        recommended_action="Run 7/14/30 day disruption scenarios",
        payload={"decision_clock": "06:00"},
    ))

    # --- Evidence (state.evidence — 4 cited sources) ---
    db.add_all([
        m.Evidence(source="Maritime security bulletin", note="Alert near Persian Gulf approaches",
                   reliability=0.88, freshness_minutes=6, owner="Maritime Risk Agent",
                   fallback_source="Coast guard advisory feed"),
        m.Evidence(source="Commodity price feed", note="Brent volatility breached threshold",
                   reliability=0.92, freshness_minutes=9, owner="Commodity Agent",
                   fallback_source="Secondary exchange feed"),
        m.Evidence(source="AIS congestion monitor", note="Queue length increased near Hormuz corridor",
                   reliability=0.84, freshness_minutes=11, owner="Maritime Risk Agent",
                   fallback_source="Port authority notices"),
        m.Evidence(source="Internal import flow model", note="43% exposure mapped to affected corridor",
                   reliability=0.90, freshness_minutes=14, owner="Risk Intelligence",
                   fallback_source="Historical import ledger"),
    ])

    # --- Users (RBAC seed) ---
    db.add_all([
        m.User(username="viewer", full_name="Read-Only Analyst", role="viewer",
               hashed_password=hash_password("viewer123")),
        m.User(username="analyst", full_name="Risk Analyst", role="analyst",
               hashed_password=hash_password("analyst123")),
        m.User(username="approver", full_name="Policy Approver", role="approver",
               hashed_password=hash_password("approver123")),
        m.User(username="admin", full_name="Platform Admin", role="admin",
               hashed_password=hash_password("admin123")),
    ])

    db.commit()


def init_and_seed() -> None:
    """Create tables and seed — used at startup and by tests."""
    from ..db.session import Base, engine, SessionLocal
    # Import models module to ensure all tables are registered on Base.metadata.
    from ..domain import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()
