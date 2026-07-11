"""KnowledgeGraph interface — one contract, swappable backends."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class KnowledgeGraph(ABC):
    @abstractmethod
    def add_node(self, node_id: str, kind: str, **attrs: Any) -> None: ...

    @abstractmethod
    def add_edge(self, src: str, dst: str, relation: str, **attrs: Any) -> None: ...

    @abstractmethod
    def neighbors(self, node_id: str, relation: str | None = None) -> list[str]: ...

    @abstractmethod
    def nodes(self, kind: str | None = None) -> list[dict]: ...

    @abstractmethod
    def edges(self, relation: str | None = None) -> list[dict]: ...

    @abstractmethod
    def affected_by_risk(self, chokepoint_id: str) -> dict: ...

    @abstractmethod
    def clear(self) -> None: ...
