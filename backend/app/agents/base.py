"""Agent base class and result envelope."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentResult:
    agent: str
    summary: str
    detail: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"agent": self.agent, "summary": self.summary, "detail": self.detail}


class Agent(ABC):
    #: Human-facing agent name (matches plan §7 "Recommended Agents").
    name: str = "Agent"

    @abstractmethod
    def run(self, context: dict) -> AgentResult:
        """Consume shared `context`, return a recommendation. Must not execute actions."""
        ...
