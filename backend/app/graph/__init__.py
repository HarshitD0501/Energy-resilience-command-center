"""Knowledge graph package (plan.md §2 relationships).

`get_graph()` returns the configured backend: an embedded networkx graph by default,
or a Neo4j-backed graph when GRAPH_BACKEND=neo4j.
"""
from ..config import get_settings
from .base import KnowledgeGraph
from .networkx_graph import NetworkxGraph

_instance: KnowledgeGraph | None = None


def get_graph() -> KnowledgeGraph:
    global _instance
    if _instance is not None:
        return _instance
    settings = get_settings()
    if settings.graph_backend == "neo4j":
        from .neo4j_graph import Neo4jGraph
        _instance = Neo4jGraph()
    else:
        _instance = NetworkxGraph()
    return _instance


__all__ = ["KnowledgeGraph", "NetworkxGraph", "get_graph"]
