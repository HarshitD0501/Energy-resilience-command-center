# Energy Resilience Command Center

An AI-driven **Energy Supply Chain Resilience** platform for import-dependent economies.
It continuously monitors geopolitical and logistics risk signals, models disruption
scenarios, optimizes procurement rerouting and strategic-reserve drawdown, and generates
evidence-backed executive recommendations — always behind human approval.

This repository implements the [`plan.md`](plan.md) architecture as **real, runnable
software**, starting from the plan's own "First Production Slice": the end-to-end Strait
of Hormuz crisis workflow.

```
Signal detected → Risk scored → Scenario simulated → Alternatives ranked
→ SPR drawdown planned → Executive brief produced → Human approves
```

## Architecture

A Python/FastAPI backend serves both the REST API and the existing dashboard from one
process. Every infra dependency is **embedded by default** (runs with nothing but
Python) and **swappable** to real infrastructure via environment variables.

| Layer (plan.md) | Implementation | Embedded default | Production adapter |
|---|---|---|---|
| Risk Intelligence (§1) | `services/risk_intelligence.py` | deterministic scoring + entity extraction | + LLM extraction |
| Digital Twin (§2) | `graph/` + `graph/builder.py` | `networkx` graph | Neo4j (`GRAPH_BACKEND=neo4j`) |
| Scenario Engine (§3) | `services/scenario_engine.py` | deterministic (ports `app.js`) | — |
| Procurement (§4) | `services/procurement.py` | optimization ranking | — |
| Strategic Reserve (§5) | `services/reserve.py` | drawdown + exhaustion forecast | — |
| RAG / Evidence (§6) | `services/rag.py` + `data/corpus/` | TF-IDF retrieval | + Claude grounding |
| Multi-Agent System (§7) | `agents/` | 7 agents + orchestrator | + LLM narratives |
| Persistence | `db/` + `domain/models.py` | SQLite | Postgres/PostGIS (`DATABASE_URL`) |
| Event streaming | `bus/` | in-process asyncio | Kafka/Redpanda (`BUS_BACKEND=kafka`) |
| Ingestion | `ingestion/` | mock connectors + APScheduler | real HTTP feeds (add API keys) |
| Auth / RBAC | `auth/` | JWT, 4 roles | — |
| Governance / Observability | `governance/` | audit log + Prometheus `/metrics` | — |
| Command Center UI | `index.html` / `app.js` / `styles.css` | consumes the API, offline fallback | — |

## Run it (embedded mode — no Docker, no external services)

Requires Python 3.11+.

```bash
# 1. install
python -m venv .venv
.venv\Scripts\pip install -r backend/requirements.txt      # Windows
# source .venv/bin/activate && pip install -r backend/requirements.txt   # macOS/Linux

# 2. start (serves API + dashboard together)
.venv\Scripts\python -m uvicorn backend.app.main:app --reload
```

Then open:
- **Dashboard:** http://127.0.0.1:8000/
- **API docs (Swagger):** http://127.0.0.1:8000/docs
- **Metrics:** http://127.0.0.1:8000/metrics

Windows one-liner: `./run.ps1` (creates the venv on first run). Tests: `./run.ps1 -Test`.

### Sign-in (RBAC)

Seeded users (password = `<username>123`): `viewer`, `analyst`, `approver`, `admin`.
Approving a recommendation requires the **approver** role — this enforces the plan's
"humans approve actions" rule. Use the sidebar sign-in on the dashboard.

## Tests

```bash
.venv\Scripts\python -m pytest backend/tests -q
```

46 tests cover engine formula-parity with the original dashboard, RAG retrieval,
multi-agent orchestration, and the full API surface incl. auth/RBAC.

## Key API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/risk` | current explainable risk alert + evidence |
| GET | `/api/twin` | digital-twin map (nodes + routes) |
| GET | `/api/twin/impact?chokepoint=hormuz` | knowledge-graph impact query |
| POST | `/api/scenario` | run a disruption scenario `{severity, duration}` |
| GET | `/api/procurement` | ranked alternate supplier routes |
| POST | `/api/reserve` | SPR drawdown plan |
| POST | `/api/agents/run` | full multi-agent orchestration |
| POST | `/api/brief` | executive crisis brief |
| GET/POST | `/api/audit` | governance audit log |
| POST | `/api/recommendations/{id}/approve` | approver-only approval |
| GET | `/metrics` | Prometheus metrics |

## Full-infra mode (optional — needs Docker)

`docker compose up` brings up Postgres/PostGIS, Neo4j, Redpanda (Kafka), and Redis, then
set the matching env vars (see `docker-compose.yml` / `.env.example`) so the same code
uses the real services via the adapters. Kubernetes manifests are in `deploy/k8s/`.

## Notes on scope & honesty

- **LLM:** the platform uses Anthropic Claude for prose (news extraction, evidence
  grounding, the executive brief) **when a raw Anthropic API key is set** in
  `ANTHROPIC_API_KEY`. A Claude Code client token will *not* work for direct API calls;
  in that case the platform automatically runs in **deterministic mode** — fully
  functional, just without LLM-generated narrative. Quantitative outputs are always
  deterministic and auditable by design (they never depend on the LLM).
- **Live data feeds** (Brent/WTI/Dubai prices, AIS, news, sanctions) require paid
  subscriptions. They are implemented as **mock connectors behind a real
  `SourceConnector` interface** that produce realistic synthetic signals; swap in an
  HTTP implementation + key to go live, with no other code changes.
- **git:** this working copy had an empty/uninitialized `.git`. Run `git init` to start
  version control; nothing here assumes an existing history.

## Repository layout

```
backend/app/
  config.py            settings (env-driven, embedded defaults)
  domain/              ORM models + Pydantic schemas
  db/                  engine, session, seed
  services/            deterministic engines + RAG
  graph/               knowledge graph (networkx / neo4j)
  bus/                 event bus (inprocess / kafka)
  ingestion/           source connectors + scheduler
  agents/              multi-agent system + orchestrator + briefing
  auth/                password hashing, JWT, RBAC deps
  governance/          audit + Prometheus metrics
  api/                 routers
  main.py              app wiring + static mount
backend/tests/         pytest suite
backend/migrations/    Alembic (for Postgres)
deploy/k8s/            Kubernetes manifests
index.html app.js styles.css   dashboard (served at /)
Dockerfile docker-compose.yml   containerization
```
