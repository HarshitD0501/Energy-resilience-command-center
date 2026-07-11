"""Process-wide runtime singletons (ingestion scheduler).

Kept in a tiny module so API routes and the app lifespan can share the same live
scheduler instance without circular imports.
"""
from __future__ import annotations

from .ingestion.scheduler import IngestionScheduler

_scheduler: IngestionScheduler | None = None


def set_scheduler(scheduler: IngestionScheduler | None) -> None:
    global _scheduler
    _scheduler = scheduler


def get_scheduler() -> IngestionScheduler | None:
    return _scheduler
