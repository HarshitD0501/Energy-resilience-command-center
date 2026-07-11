"""Embedded knowledge graph over networkx (default backend).

Projects the relational entities + plan §2 relationships into a directed multigraph
and answers impact queries such as "which routes/refineries/suppliers are affected if
this chokepoint is disrupted?".
"""
from __future__ import annotations

from typing import Any

import networkx as nx

from .base import KnowledgeGraph


class NetworkxGraph(KnowledgeGraph):
    def __init__(self) -> None:
        self.g = nx.MultiDiGraph()

    def add_node(self, node_id: str, kind: str, **attrs: Any) -> None:
        self.g.add_node(node_id, kind=kind, **attrs)

    def add_edge(self, src: str, dst: str, relation: str, **attrs: Any) -> None:
        self.g.add_edge(src, dst, key=relation, relation=relation, **attrs)

    def neighbors(self, node_id: str, relation: str | None = None) -> list[str]:
        if node_id not in self.g:
            return []
        out = []
        for _, dst, data in self.g.out_edges(node_id, data=True):
            if relation is None or data.get("relation") == relation:
                out.append(dst)
        return sorted(set(out))

    def nodes(self, kind: str | None = None) -> list[dict]:
        return [
            {"id": n, **d}
            for n, d in self.g.nodes(data=True)
            if kind is None or d.get("kind") == kind
        ]

    def edges(self, relation: str | None = None) -> list[dict]:
        return [
            {"src": u, "dst": v, **d}
            for u, v, d in self.g.edges(data=True)
            if relation is None or d.get("relation") == relation
        ]

    def affected_by_risk(self, chokepoint_id: str) -> dict:
        """Traverse: chokepoint <- route -> destination(port/refinery) and suppliers."""
        routes, destinations, suppliers = set(), set(), set()
        for u, v, data in self.g.edges(data=True):
            if data.get("relation") == "passes_through" and v == chokepoint_id:
                routes.add(u)
        for route in routes:
            for _, dst, data in self.g.out_edges(route, data=True):
                if data.get("relation") == "delivers_to":
                    destinations.add(dst)
                if data.get("relation") == "originates_from":
                    suppliers.add(dst)
            for src, _, data in self.g.in_edges(route, data=True):
                if data.get("relation") == "supplies_via":
                    suppliers.add(src)
        return {
            "chokepoint": chokepoint_id,
            "routes": sorted(routes),
            "destinations": sorted(destinations),
            "suppliers": sorted(suppliers),
        }

    def clear(self) -> None:
        self.g.clear()
