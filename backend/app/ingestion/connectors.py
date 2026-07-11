"""Mock source connectors — realistic synthetic signals for each plan data source.

These implement the same SourceConnector interface a real feed would. Output varies
deterministically with the tick counter (no wall-clock randomness, so runs are
reproducible and resumable). To go live, implement `poll()` with an HTTP call to the
real provider and set the API key — nothing else in the pipeline changes.
"""
from __future__ import annotations

from .base import Signal, SourceConnector


class MaritimeNewsConnector(SourceConnector):
    kind, name = "news", "Maritime security bulletin"
    owner, reliability = "News Intelligence Agent", 0.88
    fallback_source = "Coast guard advisory feed"

    _HEADLINES = [
        "Naval patrol increases near Persian Gulf approaches amid rising tension",
        "Shipping advisory issued for vessels transiting the Strait of Hormuz",
        "Insurers widen war-risk premiums for Gulf crude tankers",
    ]

    def poll(self, tick: int) -> list[Signal]:
        headline = self._HEADLINES[tick % len(self._HEADLINES)]
        return [Signal(
            source=self.name, kind=self.kind, note=headline,
            reliability=self.reliability, freshness_minutes=6, owner=self.owner,
            fallback_source=self.fallback_source,
            entities={"chokepoints": ["Strait of Hormuz"], "commodities": ["crude"]},
        )]


class SanctionsConnector(SourceConnector):
    kind, name = "sanctions", "Sanctions & events database"
    owner, reliability = "News Intelligence Agent", 0.9
    fallback_source = "Regulatory bulletin archive"

    def poll(self, tick: int) -> list[Signal]:
        if tick % 4 != 0:                      # sanctions update less frequently
            return []
        return [Signal(
            source=self.name, kind=self.kind,
            note="No new supplier sanctions; monitoring Gulf exporters",
            reliability=self.reliability, freshness_minutes=30, owner=self.owner,
            fallback_source=self.fallback_source, entities={"countries": ["Iran", "Iraq"]},
        )]


class AISCongestionConnector(SourceConnector):
    kind, name = "ais", "AIS congestion monitor"
    owner, reliability = "Maritime Risk Agent", 0.84
    fallback_source = "Port authority notices"

    def poll(self, tick: int) -> list[Signal]:
        queue = 18 + (tick % 5) * 3            # deterministic queue-length wobble
        return [Signal(
            source=self.name, kind=self.kind,
            note=f"Queue length increased near Hormuz corridor ({queue} vessels waiting)",
            reliability=self.reliability, freshness_minutes=11, owner=self.owner,
            fallback_source=self.fallback_source, metrics={"queue_length": queue},
            entities={"chokepoints": ["Hormuz"]},
        )]


class CommodityPriceConnector(SourceConnector):
    kind, name = "price", "Commodity price feed"
    owner, reliability = "Commodity Agent", 0.92
    fallback_source = "Secondary exchange feed"

    def poll(self, tick: int) -> list[Signal]:
        brent = round(92.0 + (tick % 6) * 1.4, 2)   # deterministic price drift
        breached = brent > 95
        return [Signal(
            source=self.name, kind=self.kind,
            note=(f"Brent at ${brent}/bbl" + (" — volatility breached threshold" if breached else "")),
            reliability=self.reliability, freshness_minutes=9, owner=self.owner,
            fallback_source=self.fallback_source,
            metrics={"brent": brent, "threshold_breached": breached},
            entities={"commodities": ["Brent"]},
        )]


class FreightConnector(SourceConnector):
    kind, name = "freight", "Freight & tanker availability"
    owner, reliability = "Commodity Agent", 0.8
    fallback_source = "Broker fixtures archive"

    def poll(self, tick: int) -> list[Signal]:
        rate = 55 + (tick % 4) * 6
        return [Signal(
            source=self.name, kind=self.kind,
            note=f"VLCC Gulf-India freight index at {rate} (Worldscale)",
            reliability=self.reliability, freshness_minutes=20, owner=self.owner,
            fallback_source=self.fallback_source, metrics={"ws_index": rate},
        )]


class PortCongestionConnector(SourceConnector):
    kind, name = "port", "Port congestion data"
    owner, reliability = "Maritime Risk Agent", 0.82
    fallback_source = "Terminal operator reports"

    def poll(self, tick: int) -> list[Signal]:
        dwell = round(1.5 + (tick % 3) * 0.4, 1)
        return [Signal(
            source=self.name, kind=self.kind,
            note=f"Mumbai crude berth dwell time {dwell} days",
            reliability=self.reliability, freshness_minutes=25, owner=self.owner,
            fallback_source=self.fallback_source, metrics={"dwell_days": dwell},
        )]


ALL_CONNECTORS: list[SourceConnector] = [
    MaritimeNewsConnector(),
    SanctionsConnector(),
    AISCongestionConnector(),
    CommodityPriceConnector(),
    FreightConnector(),
    PortCongestionConnector(),
]
