# System Architecture — Quant AI

## 1. Architectural Style

Quant AI follows a **modular monolith + separate worker processes** architecture (see [ADR-001](./00_CANONICAL_DECISIONS.md)). It avoids premature microservices and Kubernetes while keeping long-lived ingestion workers decoupled from API restarts.

```text
Browser (Next.js 15 App Router — apps/web)
        │  HTTPS / Typed API Client (packages/api-contracts)
        ▼
FastAPI Backend (apps/api — Python 3.12)
        ├── Pure Domain & Quant Core (packages/quant-core)
        ├── PostgreSQL 16 (SQLAlchemy 2 Async + Alembic)
        └── Redis 7 (Cache, latest market state, pub/sub)

[Planned Phases 2–6]
Separate Worker Entrypoints (market-data, news, alerts, ai-agents, research)
        └── Immutable Raw Parquet Storage (local / S3-compatible object store)
```

## 2. Monorepo Structure

| Package / App | Stack | Status |
| --- | --- | --- |
| `apps/api` | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, structlog | **Implemented (Starter)** |
| `apps/web` | Next.js 15, React 19, TypeScript, Tailwind CSS, shadcn/ui, Zod, TanStack Query | **Implemented (Starter)** |
| `packages/quant-core` | Pure Python 3.12, NumPy, Polars, SciPy (no I/O or LLM imports) | **Implemented (Core Enums, Allowlist, Clock)** |
| `packages/api-contracts` | TypeScript + Zod shared schemas for API envelopes & health | **Implemented (Starter)** |
| `workers/*` | Dedicated background worker processes | **Planned (Phase 2+)** |

## 3. Core Architectural Invariants

1. **Strict Dependency Direction:** `apps/api` depends on `packages/quant-core`. `packages/quant-core` never imports `fastapi`, `httpx`, `sqlalchemy`, `redis`, or any LLM SDK.
2. **Typed API Boundary:** All API responses follow `/api/v1` versioning, canonical error envelopes (`error.code`, `error.message`, `error.request_id`, `error.occurred_at`), and `X-Request-Id` headers.
3. **UTC Storage / IST Presentation:** All backend timestamps are UTC (`TIMESTAMPTZ`). Conversion to `Asia/Kolkata` happens at the presentation/clock boundary.
4. **Exact Financial Types:** Prices and capital use `Decimal` in Python and `NUMERIC` in PostgreSQL. Missing values are `None`/`NULL`, never `0`.
5. **Observability:** Structured JSON logging with request correlation IDs and OpenTelemetry-ready tracing hooks (`OTEL_EXPORTER_OTLP_ENDPOINT`).

## 4. Future Architecture (Deferred Until Justified)

- **LangGraph** (`AgentRuntime` interface): Phase 5 for bounded, auditable AI research workflows.
- **Parquet + S3-compatible object storage**: Phase 2/6 for immutable raw tick and option-chain archival.
- **Temporal**: Explicitly deferred until durable workflows require cross-worker multi-hour human-in-the-loop recovery (ADR-007).
