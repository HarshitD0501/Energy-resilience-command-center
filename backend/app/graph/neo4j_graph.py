"""Neo4j-backed knowledge graph adapter (optional; used when GRAPH_BACKEND=neo4j).

Same interface as NetworkxGraph. Requires the `neo4j` driver and a running Neo4j
(provided by docker-compose). Imported lazily so the default embedded run never needs
the driver installed.
"""
from __future__ import annotations

from typing import Any

from ..config import get_settings
from .base import KnowledgeGraph


class Neo4jGraph(KnowledgeGraph):
    def __init__(self) -> None:
        from neo4j import GraphDatabase  # lazy import

        s = get_settings()
        self._driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))

    def add_node(self, node_id: str, kind: str, **attrs: Any) -> None:
        with self._driver.session() as session:
            session.run(
                "MERGE (n:Entity {id: $id}) SET n.kind = $kind, n += $attrs",
                id=node_id, kind=kind, attrs=attrs,
            )

    def add_edge(self, src: str, dst: str, relation: str, **attrs: Any) -> None:
        with self._driver.session() as session:
            session.run(
                "MATCH (a:Entity {id:$src}), (b:Entity {id:$dst}) "
                "MERGE (a)-[r:REL {relation:$relation}]->(b) SET r += $attrs",
                src=src, dst=dst, relation=relation, attrs=attrs,
            )

    def neighbors(self, node_id: str, relation: str | None = None) -> list[str]:
        q = ("MATCH (a:Entity {id:$id})-[r:REL]->(b:Entity) "
             + ("WHERE r.relation=$rel " if relation else "")
             + "RETURN b.id AS id")
        with self._driver.session() as session:
            res = session.run(q, id=node_id, rel=relation)
            return sorted({rec["id"] for rec in res})

    def nodes(self, kind: str | None = None) -> list[dict]:
        q = "MATCH (n:Entity) " + ("WHERE n.kind=$kind " if kind else "") + "RETURN n"
        with self._driver.session() as session:
            return [dict(rec["n"]) for rec in session.run(q, kind=kind)]

    def edges(self, relation: str | None = None) -> list[dict]:
        q = ("MATCH (a:Entity)-[r:REL]->(b:Entity) "
             + ("WHERE r.relation=$rel " if relation else "")
             + "RETURN a.id AS src, b.id AS dst, r.relation AS relation")
        with self._driver.session() as session:
            return [dict(rec) for rec in session.run(q, rel=relation)]

    def affected_by_risk(self, chokepoint_id: str) -> dict:
        with self._driver.session() as session:
            routes = [r["id"] for r in session.run(
                "MATCH (route)-[:REL {relation:'passes_through'}]->(c:Entity {id:$id}) "
                "RETURN route.id AS id", id=chokepoint_id)]
            dests = [r["id"] for r in session.run(
                "MATCH (route)-[:REL {relation:'passes_through'}]->(c:Entity {id:$id}) "
                "MATCH (route)-[:REL {relation:'delivers_to'}]->(d) RETURN DISTINCT d.id AS id",
                id=chokepoint_id)]
            # Suppliers feeding the affected routes (parity with NetworkxGraph): each
            # route -[:originates_from]-> its origin supplier.
            suppliers = [r["id"] for r in session.run(
                "MATCH (route)-[:REL {relation:'passes_through'}]->(c:Entity {id:$id}) "
                "MATCH (route)-[:REL {relation:'originates_from'}]->(s) RETURN DISTINCT s.id AS id",
                id=chokepoint_id)]
        return {"chokepoint": chokepoint_id, "routes": sorted(routes),
                "destinations": sorted(dests), "suppliers": sorted(suppliers)}

    def clear(self) -> None:
        with self._driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
