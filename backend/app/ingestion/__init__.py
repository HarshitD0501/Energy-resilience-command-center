"""Ingestion layer (plan.md 'Production Data Sources' + governance).

SourceConnector is the single interface for all external feeds. Mock connectors
produce realistic synthetic signals so the platform runs offline; real HTTP
connectors implement the same interface and are swapped in when API keys exist.
"""
from .base import Signal, SourceConnector
from .connectors import ALL_CONNECTORS
from .scheduler import IngestionScheduler

__all__ = ["Signal", "SourceConnector", "ALL_CONNECTORS", "IngestionScheduler"]
