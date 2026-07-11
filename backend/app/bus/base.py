"""EventBus interface and Event envelope.

Topics model the plan's crisis workflow:
  signal.detected -> risk.scored -> scenario.triggered -> alternatives.generated
  -> reserve.planned -> brief.produced
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

# Ordered pipeline topics (documentation + validation aid).
TOPICS = [
    "signal.detected",
    "risk.scored",
    "scenario.triggered",
    "alternatives.generated",
    "reserve.planned",
    "brief.produced",
]

Handler = Callable[["Event"], Awaitable[None]]


@dataclass
class Event:
    topic: str
    payload: dict[str, Any] = field(default_factory=dict)
    source: str = "system"


class EventBus(ABC):
    @abstractmethod
    async def publish(self, event: Event) -> None: ...

    @abstractmethod
    def subscribe(self, topic: str, handler: Handler) -> None: ...

    @abstractmethod
    def recent(self, limit: int = 50) -> list[dict]: ...
