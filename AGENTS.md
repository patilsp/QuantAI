# AGENTS.md — Autonomous Engineering Agent Protocol for Quant AI

> This file is the primary entrypoint for AI coding agents working in this repository.
> Read this file before modifying any code, configuration, or documentation.

## 1. Mission & Product Boundaries

Quant AI is a **private** AI-assisted quantitative trading intelligence and research platform for Indian equity derivatives.

- **Users:** 1 primary owner, expandable to 2–5 trusted users. **No public registration, no SaaS billing, no subscriptions.**
- **Instruments:** `NIFTY` and `BANKNIFTY` intraday options buying (`CE`/`PE`, `BUY`, `INTRADAY`) only. `INDIAVIX` is context-only.
- **Broker:** DhanHQ API v2 only (read-only market intelligence; **no live order placement**).
- **Execution:** Manual execution by the owner only.

## 2. Non-Negotiable Engineering Rules

1. **No live trading or order placement.** Order-placement routes, broker order methods, and `SELL` option-writing enums must remain absent from the codebase. Negative capability is tested in `apps/api/tests/test_governance.py`.
2. **No autonomous trading predictions or LLM execution authority.** Deterministic code (future Risk Guardian) owns all risk vetoes. No LLM can approve or execute trades.
3. **No secrets in Git or LLM context.** Never hardcode credentials, API keys, or DhanHQ tokens. Broker credentials must never enter LLM prompts or agent state.
4. **No fabricated data.** Missing values must be `None`/`NULL` — never `0`. Raw market data must be stored immutably with exchange timestamps, receipt timestamps, source, and schema version.
5. **Exact decimal arithmetic for money.** Use `Decimal` in Python and `NUMERIC` in PostgreSQL. Never use `float` for prices, capital, or PnL.
6. **UTC in storage, IST in display.** All database timestamps are `TIMESTAMPTZ` in UTC. Display converts to `Asia/Kolkata`.
7. **Pure quantitative core.** `packages/quant-core` must never import `httpx`, `redis`, `sqlalchemy`, or LLM SDKs.
8. **Verify before claiming done.** Never claim a feature works without running automated tests, type checks, and linters.

## 3. Repository Map

| Path | Responsibility |
| --- | --- |
| `apps/api/` | FastAPI backend, Alembic migrations, SQLAlchemy 2 models, Redis client, API tests |
| `apps/web/` | Next.js App Router dashboard shell (TypeScript, Tailwind CSS, shadcn/ui, TanStack Query, Zod) |
| `packages/quant-core/` | Pure Python domain enums, instrument validation, market clock, future NumPy/Polars/SciPy analytics |
| `packages/api-contracts/` | Shared TypeScript + Zod schemas for API envelopes and endpoints |
| `docs/` | Architecture, product requirements, data dictionary, security, testing, deployment, and decision log |
| `docs/implementation/` | Phase-by-phase implementation specs and acceptance criteria |
| `.github/workflows/` | CI pipeline definitions |

## 4. Standard Agent Workflow

Every agent task must follow this loop:

1. **Orient:** Read `AGENTS.md`, `docs/SYSTEM_ARCHITECTURE.md`, and `docs/DEVELOPMENT_ROADMAP.md`.
2. **Select approved task:** Inspect `docs/implementation/` to find the next approved, incomplete phase task and its acceptance criteria.
3. **Check invariants:** Verify the change respects `docs/00_CANONICAL_DECISIONS.md` and `docs/SECURITY_AND_RISK.md`.
4. **Implement:** Make minimal, well-typed, atomic changes with corresponding tests.
5. **Verify:** Run all quality gates:
   - Backend: `ruff check .`, `ruff format --check .`, `mypy --strict`, `pytest`
   - Frontend: `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build`
6. **Update docs:** Keep "Implemented" vs. "Planned" sections accurate in `docs/` and record architectural choices in `docs/DECISION_LOG.md`.
7. **Prepare PR:** Follow `.github/PULL_REQUEST_TEMPLATE.md` with exact verification output.

## 5. Toolchain Notes (Windows Host)

- Use `py -3.12` (or `.venv\Scripts\python.exe`) instead of bare `python` on Windows.
- Use `pnpm` (`9.10.0`) for all Node/TypeScript workspace commands.
- Do not chain shell commands with `&&` in Windows PowerShell 5.1; run commands sequentially or via `Makefile`.
