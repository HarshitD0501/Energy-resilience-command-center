"""Kafka/Redpanda event bus adapter (optional; BUS_BACKEND=kafka).

Same interface as InProcessBus. Requires `confluent-kafka` and a running broker
(provided by docker-compose). Imported lazily so the default run never needs it.
A local consumer thread mirrors messages into an in-memory ring for `recent()`.
"""
from __future__ import annotations

import json
import threading
from collections import deque

from ..config import get_settings
from .base import Event, EventBus, Handler, TOPICS


class KafkaBus(EventBus):
    def __init__(self) -> None:
        from confluent_kafka import Consumer, Producer  # lazy import

        s = get_settings()
        self._producer = Producer({"bootstrap.servers": s.kafka_brokers})
        self._handlers: dict[str, list[Handler]] = {}
        self._history: deque[dict] = deque(maxlen=200)
        self._seq = 0
        self._consumer = Consumer({
            "bootstrap.servers": s.kafka_brokers,
            "group.id": "energy-resilience",
            "auto.offset.reset": "latest",
        })
        self._consumer.subscribe(list(TOPICS))
        threading.Thread(target=self._poll_loop, daemon=True).start()

    async def publish(self, event: Event) -> None:
        self._producer.produce(event.topic, json.dumps(
            {"payload": event.payload, "source": event.source}).encode())
        self._producer.poll(0)

    def subscribe(self, topic: str, handler: Handler) -> None:
        self._handlers.setdefault(topic, []).append(handler)

    def recent(self, limit: int = 50) -> list[dict]:
        return list(reversed(list(self._history)[-limit:]))

    def _poll_loop(self) -> None:
        while True:
            msg = self._consumer.poll(1.0)
            if msg is None or msg.error():
                continue
            self._seq += 1
            data = json.loads(msg.value())
            self._history.append({"seq": self._seq, "topic": msg.topic(), **data})
