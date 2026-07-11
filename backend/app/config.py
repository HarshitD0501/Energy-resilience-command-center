"""Central configuration, loaded from environment with safe embedded-mode defaults.

Every infra dependency defaults to an in-process / pip-only implementation so the
platform runs on a machine with nothing but Python installed. Setting the matching
environment variable swaps in the real service (Postgres/PostGIS, Neo4j, Kafka).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root = two levels up from this file (backend/app/config.py -> repo root).
REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Core ---
    app_name: str = "Energy Resilience Command Center"
    environment: str = "development"

    # --- Persistence: SQLite by default, Postgres when DATABASE_URL points at one ---
    database_url: str = f"sqlite:///{(REPO_ROOT / 'energy.db').as_posix()}"

    # --- Knowledge graph: "networkx" (embedded) or "neo4j" ---
    graph_backend: str = "networkx"
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "neo4j"

    # --- Event bus: "inprocess" (embedded) or "kafka" ---
    bus_backend: str = "inprocess"
    kafka_brokers: str = "localhost:9092"

    # --- Ingestion ---
    ingestion_enabled: bool = True
    ingestion_interval_seconds: int = 45

    # --- LLM (Anthropic) ---
    anthropic_api_key: str = ""
    llm_model: str = "claude-opus-4-8"
    llm_enabled: bool = True  # falls back to deterministic output if key missing / call fails

    # --- Auth ---
    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720

    # --- Static frontend ---
    serve_frontend: bool = True
    frontend_dir: str = str(REPO_ROOT)

    @property
    def llm_active(self) -> bool:
        return self.llm_enabled and bool(self.anthropic_api_key)


@lru_cache
def get_settings() -> Settings:
    # Pull ANTHROPIC_API_KEY from the ambient environment if not set via .env.
    import os

    settings = Settings()
    if not settings.anthropic_api_key and os.environ.get("ANTHROPIC_API_KEY"):
        settings.anthropic_api_key = os.environ["ANTHROPIC_API_KEY"]
    return settings
