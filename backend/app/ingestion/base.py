"""SourceConnector interface + Signal envelope with governance metadata.

Every source carries the plan's required data-governance fields: source name,
freshness, reliability, ingestion status, fallback source, owner, last validation.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class Signal:
    source: str
    kind: str                      # news|sanctions|ais|price|freight|port
    note: str
    reliability: float
    freshness_minutes: int
    owner: str
    fallback_source: str = ""
    status: str = "ingested"
    last_validation: str = "passed"
    entities: dict = field(default_factory=dict)
    metrics: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


class SourceConnector(ABC):
    kind: str = "generic"
    name: str = "Generic Source"
    owner: str = "Risk Intelligence"
    reliability: float = 0.8
    fallback_source: str = ""

    @abstractmethod
    def poll(self, tick: int) -> list[Signal]:
        """Return zero or more signals for this polling tick.

        `tick` is a monotonically increasing counter (deterministic; no wall-clock
        randomness) so synthetic connectors can vary output reproducibly.
        """
        ...
