"""Prometheus metrics (plan.md 'Success Metrics' / observability).

Exposed at GET /metrics. Tracks request latency, scenario generations, and
orchestration runs — the operational metrics the plan calls for.
"""
from __future__ import annotations

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.responses import Response

REQUEST_LATENCY = Histogram(
    "energy_request_seconds", "API request latency (s)", ["method", "path"]
)
SCENARIO_RUNS = Counter(
    "energy_scenario_runs_total", "Scenario simulations generated", ["scenario_type"]
)
ORCHESTRATION_RUNS = Counter(
    "energy_orchestration_runs_total", "End-to-end crisis workflow runs"
)


def observe_request(method: str, path: str, seconds: float) -> None:
    REQUEST_LATENCY.labels(method=method, path=path).observe(seconds)


def observe_scenario(scenario_type: str) -> None:
    SCENARIO_RUNS.labels(scenario_type=scenario_type).inc()


def observe_orchestration() -> None:
    ORCHESTRATION_RUNS.inc()


def metrics_response() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
