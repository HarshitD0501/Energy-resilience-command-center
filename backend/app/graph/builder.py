"""Build the knowledge graph and the digital-twin map projection from DB entities.

Relationships implemented (plan §2 "Core Relationships"):
  supplier  -supplies_via->  route
  route     -passes_through-> chokepoint
  route     -delivers_to->    port/refinery
  route     -originates_from->supplier
  refinery  -served_by->      port
  refinery  -accepts->        crude_grade
  supplier  -exports->        crude_grade
  reserve   -supports->       refinery
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..domain import models as m
from .base import KnowledgeGraph

# Canvas coordinates from app.js drawMap (kept in sync with seed.CANVAS_NODES).
CANVAS = {
    "hormuz": (698, 270), "persian_gulf": (618, 244), "mumbai": (866, 326),
    "jamnagar": (842, 282), "mangalore": (878, 380), "west_africa": (430, 368),
    "cape": (564, 470),
}


def build_graph(graph: KnowledgeGraph, db: Session) -> KnowledgeGraph:
    graph.clear()

    for s in db.scalars(select(m.Supplier)).all():
        graph.add_node(s.id, "supplier", label=s.name, lat=s.lat, lon=s.lon, reliability=s.reliability)
        for grade in s.grades:
            graph.add_node(grade.id, "crude_grade", label=grade.name)
            graph.add_edge(s.id, grade.id, "exports")

    for c in db.scalars(select(m.Chokepoint)).all():
        graph.add_node(c.id, "chokepoint", label=c.name, lat=c.lat, lon=c.lon, base_risk=c.base_risk)

    for p in db.scalars(select(m.Port)).all():
        graph.add_node(p.id, "port", label=p.name, lat=p.lat, lon=p.lon)

    for r in db.scalars(select(m.Refinery)).all():
        graph.add_node(r.id, "refinery", label=r.name, lat=r.lat, lon=r.lon, demand=r.demand_mbd)
        if r.port_id:
            graph.add_edge(r.id, r.port_id, "served_by")
        for grade in r.accepted_grades:
            graph.add_edge(r.id, grade.id, "accepts")

    for route in db.scalars(select(m.Route)).all():
        graph.add_node(route.id, "route", label=route.name, maritime_risk=route.maritime_risk)
        graph.add_edge(route.origin, route.id, "supplies_via")
        graph.add_edge(route.id, route.origin, "originates_from")
        graph.add_edge(route.id, route.destination, "delivers_to")
        for c in route.chokepoints:
            graph.add_edge(route.id, c.id, "passes_through")

    for res in db.scalars(select(m.StrategicReserve)).all():
        graph.add_node(res.id, "reserve", label=res.name, inventory=res.inventory_mb)
        for r in db.scalars(select(m.Refinery)).all():
            graph.add_edge(res.id, r.id, "supports")

    return graph


# --- Digital twin projection (drives the dashboard canvas) ---

_ROUTE_STYLE = [
    ("gulf_hormuz_jamnagar", "#c2410c", 7, "active"),
    ("gulf_hormuz_mumbai", "#c2410c", 5, "active"),
    ("wafrica_cape_mangalore", "#0f766e", 5, "alternate"),
    ("wafrica_cape_mumbai", "#0f766e", 4, "alternate"),
]


def twin_projection(db: Session) -> dict:
    """Return {nodes, routes} in canvas space, matching app.js drawMap layout."""
    nodes = []

    def push(node_id: str, label: str, kind: str, lat: float, lon: float, is_risk: bool = False):
        x, y = CANVAS.get(node_id, (600, 280))
        nodes.append({"id": node_id, "label": label, "kind": kind,
                      "x": float(x), "y": float(y), "lat": lat, "lon": lon, "is_risk": is_risk})

    for c in db.scalars(select(m.Chokepoint)).all():
        push(c.id, c.name, "chokepoint", c.lat, c.lon, is_risk=True)
    push("persian_gulf", "Persian Gulf", "supplier",
         *_supplier_ll(db, "persian_gulf"))
    for p in db.scalars(select(m.Port)).all():
        push(p.id, p.name, "port", p.lat, p.lon)
    for r in db.scalars(select(m.Refinery)).all():
        push(r.id, r.name, "refinery", r.lat, r.lon)
    push("west_africa", "West Africa alternate", "supplier", *_supplier_ll(db, "west_africa"))
    push("cape", "Cape route", "waypoint", -34.36, 18.47)

    node_ids = {n["id"] for n in nodes}

    # Route node-id chains mirror app.js drawRoute() calls.
    chains = {
        "gulf_hormuz_jamnagar": ["persian_gulf", "hormuz", "jamnagar"],
        "gulf_hormuz_mumbai": ["persian_gulf", "hormuz", "mumbai"],
        "wafrica_cape_mangalore": ["west_africa", "cape", "mangalore"],
        "wafrica_cape_mumbai": ["west_africa", "cape", "mumbai"],
    }
    routes = []
    for rid, color, width, kind in _ROUTE_STYLE:
        chain = [nid for nid in chains[rid] if nid in node_ids]
        routes.append({"id": rid, "node_ids": chain, "color": color, "width": width, "kind": kind})

    return {"nodes": nodes, "routes": routes}


def _supplier_ll(db: Session, sid: str) -> tuple[float, float]:
    s = db.get(m.Supplier, sid)
    return (s.lat, s.lon) if s else (0.0, 0.0)
