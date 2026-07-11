"""Event bus package (plan.md event flow).

`get_bus()` returns the configured backend: an in-process async bus by default, or a
Kafka/Redpanda-backed bus when BUS_BACKEND=kafka.
"""
from ..config import get_settings
from .base import Event, EventBus
from .inprocess import InProcessBus

_instance: EventBus | None = None


def get_bus() -> EventBus:
    global _instance
    if _instance is not None:
        return _instance
    settings = get_settings()
    if settings.bus_backend == "kafka":
        from .kafka_bus import KafkaBus
        _instance = KafkaBus()
    else:
        _instance = InProcessBus()
    return _instance


__all__ = ["Event", "EventBus", "InProcessBus", "get_bus"]
