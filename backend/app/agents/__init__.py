"""Multi-agent system (plan.md §7).

Agents produce recommendations; humans approve actions. The Orchestrator runs the
crisis workflow end-to-end and assembles the action queue. Agents never execute
procurement or policy — the human-approval rule is enforced by the orchestrator.
"""
from .base import Agent, AgentResult
from .orchestrator import Orchestrator

__all__ = ["Agent", "AgentResult", "Orchestrator"]
