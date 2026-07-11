"""FastAPI application entrypoint.

Wires the whole platform together:
  - startup: create tables, seed data, build the knowledge graph, start the event bus
    and ingestion scheduler
  - middleware: per-request Prometheus latency
  - routers: auth + core platform API
  - /metrics: Prometheus exposition
  - static mount: serves the existing dashboard (index.html/app.js/styles.css) at /

Run:  uvicorn backend.app.main:app --reload   then open http://127.0.0.1:8000/
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api.auth_routes import router as auth_router
from .api.routes import router as api_router
from .bus import get_bus
from .config import get_settings
from .db.seed import init_and_seed
from .db.session import SessionLocal
from .governance import metrics
from .graph import get_graph
from .graph.builder import build_graph
from .ingestion import ALL_CONNECTORS, IngestionScheduler
from .runtime import set_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s :: %(message)s")
log = logging.getLogger("energy.app")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- startup ---
    init_and_seed()
    db = SessionLocal()
    try:
        build_graph(get_graph(), db)
    finally:
        db.close()

    bus = get_bus()
    scheduler = IngestionScheduler(bus, ALL_CONNECTORS)
    scheduler.start()
    set_scheduler(scheduler)
    # Prime one ingestion tick so the dashboard has fresh evidence immediately.
    try:
        await scheduler.run_once()
    except Exception as exc:  # never block startup on ingestion
        log.warning("Initial ingestion tick failed: %s", exc)

    llm_state = "active" if get_settings().llm_active else "deterministic (no usable API key)"
    log.info("Energy Resilience platform ready. LLM mode: %s", llm_state)
    yield

    # --- shutdown ---
    scheduler.shutdown()
    set_scheduler(None)


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _metrics_mw(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    metrics.observe_request(request.method, request.url.path, time.perf_counter() - start)
    return response


@app.get("/metrics")
def prometheus_metrics():
    return metrics.metrics_response()


app.include_router(auth_router)
app.include_router(api_router)

# Serve the existing dashboard from the repo root at / (html=True -> index.html).
if settings.serve_frontend and Path(settings.frontend_dir).exists():
    app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
