"""Ingestion scheduler — polls connectors and publishes signals onto the event bus.

Uses APScheduler's AsyncIOScheduler so polling runs on the FastAPI event loop. Each
tick: poll every connector, persist fresh evidence, publish `signal.detected`, and
re-score the risk event (which downstream handlers react to).
"""
from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from ..bus.base import Event, EventBus
from ..config import get_settings
from ..db.session import session_scope
from ..domain import models as m
from .base import SourceConnector


class IngestionScheduler:
    def __init__(self, bus: EventBus, connectors: list[SourceConnector]) -> None:
        self.bus = bus
        self.connectors = connectors
        self.tick = 0
        self._scheduler = AsyncIOScheduler()
        self.last_signals: list[dict] = []

    def start(self) -> None:
        s = get_settings()
        if not s.ingestion_enabled:
            return
        self._scheduler.add_job(
            self._run_tick, "interval", seconds=s.ingestion_interval_seconds,
            id="ingestion", replace_existing=True, next_run_time=None,
        )
        self._scheduler.start()

    def shutdown(self) -> None:
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)

    async def _run_tick(self) -> None:
        await self.run_once()

    async def run_once(self) -> list[dict]:
        """Poll all connectors once (also callable on demand from the API)."""
        self.tick += 1
        signals = []
        for c in self.connectors:
            signals.extend(c.poll(self.tick))

        # Refresh the persisted evidence table with the latest fresh signals.
        with session_scope() as db:
            db.query(m.Evidence).delete()
            for sig in signals:
                db.add(m.Evidence(
                    source=sig.source, note=sig.note, reliability=sig.reliability,
                    freshness_minutes=sig.freshness_minutes, owner=sig.owner,
                    status=sig.status, fallback_source=sig.fallback_source,
                    last_validation=sig.last_validation,
                ))

        self.last_signals = [s.to_dict() for s in signals]
        await self.bus.publish(Event(
            topic="signal.detected",
            payload={"count": len(signals), "signals": self.last_signals},
            source="ingestion",
        ))
        return self.last_signals
