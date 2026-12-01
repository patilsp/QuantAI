# Quant AI

Private AI-assisted quantitative trading intelligence and research platform for Indian equity derivatives (`NIFTY` and `BANKNIFTY` intraday options buying, manual execution only).

> **Hard Safety Boundary:** Quant AI contains **no live order placement**, **no autonomous execution**, **no public registration**, and **no fabricated market data**. See [AGENTS.md](./AGENTS.md) and [docs/00_CANONICAL_DECISIONS.md](./docs/00_CANONICAL_DECISIONS.md).

## Monorepo Layout

```text
apps/
  api/                  FastAPI backend (Python 3.12, SQLAlchemy 2, Alembic, Redis, structlog)
  web/                  Next.js 15 App Router dashboard shell (TS, Tailwind, shadcn/ui, TanStack Query)
packages/
  quant-core/           Pure Python domain enums, allowlist, IST clock, NumPy/Polars/SciPy baseline
  api-contracts/        Shared TypeScript + Zod API schemas
docs/                   Architecture, requirements, data dictionary, security, testing, roadmap
docs/implementation/    Phase-by-phase specifications and acceptance criteria
```

## Prerequisites

- **Python:** `3.12` (on Windows, invoke `py -3.12` rather than bare `python`)
- **Node.js:** `22.14.0` (`.nvmrc`)
- **pnpm:** `9.10.0`
- **Docker Desktop + Compose:** Required to run PostgreSQL 16 and Redis 7 locally

## Local Setup

1. Copy environment template:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Install Python dependencies (Windows):
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -e packages/quant-core -e "apps/api[dev]"
   ```
3. Install Node/TypeScript workspace dependencies:
   ```powershell
   pnpm install
   ```
4. Start PostgreSQL 16 and Redis 7 (requires Docker Desktop):
   ```powershell
   docker compose up -d postgres redis
   .\.venv\Scripts\python.exe -m alembic -c apps/api/alembic.ini upgrade head
   ```
5. Run backend and frontend locally:
   ```powershell
   # Terminal 1 — FastAPI (http://127.0.0.1:8000)
   .\.venv\Scripts\python.exe -m uvicorn quant_api.main:app --reload --host 127.0.0.1 --port 8000

   # Terminal 2 — Next.js (http://127.0.0.1:3000)
   pnpm dev:web
   ```

## Verification Commands

### Backend
```powershell
.\.venv\Scripts\python.exe -m ruff check apps/api packages/quant-core
.\.venv\Scripts\python.exe -m ruff format --check apps/api packages/quant-core
.\.venv\Scripts\python.exe -m mypy --strict apps/api/src packages/quant-core/src
.\.venv\Scripts\python.exe -m pytest
```

### Frontend & Contracts
```powershell
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

## Documentation Index

- [Product Requirements](./docs/PRODUCT_REQUIREMENTS.md)
- [System Architecture](./docs/SYSTEM_ARCHITECTURE.md)
- [Data Dictionary](./docs/DATA_DICTIONARY.md)
- [DhanHQ v2 Integration](./docs/DHAN_INTEGRATION.md)
- [Security & Risk](./docs/SECURITY_AND_RISK.md)
- [AI Agent Architecture](./docs/AI_AGENT_ARCHITECTURE.md)
- [Database Design](./docs/DATABASE_DESIGN.md)
- [Development Roadmap](./docs/DEVELOPMENT_ROADMAP.md)
- [Testing Strategy](./docs/TESTING_STRATEGY.md)
- [Deployment Guide](./docs/DEPLOYMENT_GUIDE.md)
- [Decision Log](./docs/DECISION_LOG.md)
- [Implementation Specs](./docs/implementation/README.md)
