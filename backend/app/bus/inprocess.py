"""In-process asyncio event bus (default backend).

Handlers are invoked concurrently per publish. A bounded ring buffer keeps the most
recent events so the dashboard/API can display live pipeline activity.
"""
from __future__ import annotations

import asyncio
from collections import deque

from .base import Event, EventBus, Handler


class InProcessBus(EventBus):
    def __init__(self, history: int = 200) -> None:
        self._handlers: dict[str, list[Handler]] = {}
        self._history: deque[dict] = deque(maxlen=history)
        self._seq = 0

    async def publish(self, event: Event) -> None:
        self._seq += 1
        self._history.append({"seq": self._seq, "topic": event.topic,
                              "source": event.source, "payload": event.payload})
        handlers = list(self._handlers.get(event.topic, []))
        if handlers:
            await asyncio.gather(*(h(event) for h in handlers), return_exceptions=True)

    def subscribe(self, topic: str, handler: Handler) -> None:
        self._handlers.setdefault(topic, []).append(handler)

    def recent(self, limit: int = 50) -> list[dict]:
        items = list(self._history)[-limit:]
        return list(reversed(items))
