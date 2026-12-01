# Decision Log — Quant AI

> Append-only Architectural Decision Record (ADR) log. Core frozen decisions ADR-001 through ADR-018 are defined in [00_CANONICAL_DECISIONS.md](./00_CANONICAL_DECISIONS.md). Decisions made during repository bootstrap are appended below.

---

### ADR-019 — Python Virtual Environment & Dependency Pinning Strategy — 2026-12-01
- **Status:** accepted
- **Context:** `uv` is not pre-installed on the Windows development host, while Python 3.12 (`py -3.12`) and `pip 24.0` are installed. Dependencies must be pinned and reproducible across Windows dev and Linux Docker/CI environments.
- **Decision:** Define project dependencies cleanly in `apps/api/pyproject.toml` and `packages/quant-core/pyproject.toml`, install into a local `.venv`, and commit a pinned `apps/api/requirements.lock` generated from verified compatible versions. Support `uv` seamlessly when available while keeping standard `pip` + `pyproject.toml` fully functional in CI and Docker.
- **Consequences:** Works immediately on the current host and in GitHub Actions without requiring manual `uv` bootstrap, while remaining 100% compatible with `uv` migration later.

### ADR-020 — Shared API Contracts Package (`packages/api-contracts`) — 2026-12-01
- **Status:** accepted
- **Context:** The Next.js frontend and FastAPI backend must share strict, validated data structures for error envelopes, canonical enums, and health/system payloads without duplicating ad-hoc TypeScript interfaces.
- **Decision:** Create a workspace package `packages/api-contracts` exporting Zod schemas and inferred TypeScript types that mirror the Pydantic models in `apps/api/src/quant_api/schemas/` and enums in `packages/quant-core/src/quant_core/enums.py`. All frontend API calls go through `apps/web/src/lib/api-client.ts` and validate responses with Zod.
- **Consequences:** Runtime validation catches backend/frontend drift immediately; adding new endpoints requires updating both Pydantic schemas and Zod contracts.

### ADR-021 — Minimal Quantitative Dependencies in Starter Phase — 2026-12-01
- **Status:** accepted
- **Context:** The project mission specifies NumPy, Polars, SciPy, Pytest, and Hypothesis for quantitative computing, while avoiding bloated unverified installs.
- **Decision:** Install and pin the core quantitative baseline (`numpy`, `polars`, `scipy`) alongside `pytest` and `hypothesis` in the Python environment, and verify compatibility on Python 3.12. Defer `pandas`, `langgraph`, `temporalio`, and broker SDKs until their respective phases explicitly justify them.
- **Consequences:** Keeps the starter image lean and fast while proving the core quant stack compiles and passes tests from day one.

---

### ADR-022 — Isolate DhanHQ v2 I/O Adapter Outside Pure `packages/quant-core` — 2026-12-01
- **Status:** accepted (implemented in Phase 2 as `packages/broker-dhan/`)
- **Context:** ADR-003 originally placed DhanHQ broker code under `quant_core/brokers/dhan/`, which conflicts with the strict zero-I/O invariant enforced on `packages/quant-core` by `docs/00_CANONICAL_DECISIONS.md` §6.3, `AGENTS.md`, and `apps/api/tests/test_governance.py`.
- **Decision:** Keep `packages/quant-core` 100% pure (domain enums, instrument allowlist, clock, Risk Guardian, NumPy/Polars/SciPy analytics) and place the Phase 2 read-only DhanHQ v2 HTTP/WebSocket adapter in a dedicated `packages/broker-dhan/` package (or `apps/api/src/quant_api/brokers/dhan/`).
- **Consequences:** Preserves broker isolation and swapability while keeping `quant-core` deterministic, testable without network mocks, and free of HTTP/SDK dependencies.

---

### ADR-023 — Support Managed Neon PostgreSQL + Vercel Frontend Hybrid Deployment — 2026-12-01
- **Status:** accepted
- **Context:** The owner prefers running PostgreSQL on Neon and hosting `apps/web` on Vercel without requiring local Docker Desktop during development.
- **Decision:** Support Neon PostgreSQL URLs natively in `DatabaseManager` and Alembic (`prepare_async_database_url` normalizes `postgres://`/`postgresql://` and `?sslmode=require&channel_binding=require` for `asyncpg`), and support first-party `/api/v1/*` rewrites in `apps/web/next.config.ts` via `QUANT_API_PROXY_TARGET` so `HttpOnly; SameSite=Lax` cookies work on Vercel. Keep an always-on Python host (local in dev, India-region host/VPS in Phase 2+) for `apps/api` and persistent DhanHQ WebSocket workers.
- **Consequences:** Eliminates local Docker as a Phase 1 blocker while preserving Docker Compose parity and keeping persistent Phase 2+ market-data WebSocket workers off serverless platforms.
