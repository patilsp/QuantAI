# Testing Strategy — Quant AI

## 1. Core Principles

- Every meaningful feature requires automated tests.
- Never fabricate test results or claim a feature works without empirical verification.
- **Negative capabilities are tested properties:** automated governance tests must fail if order-placement routes, public registration routes, or forbidden imports enter the codebase.

## 2. Test Pyramid

| Layer | Tools | Scope | Status |
| --- | --- | --- | --- |
| Pure Domain & Quant Tests | `pytest`, `hypothesis` | `packages/quant-core` enums, instrument allowlist, market clock, future Greeks/math invariants | **Implemented** |
| Backend API & Governance Tests | `pytest`, `httpx` (`ASGITransport`) | Health endpoints, error envelope, request IDs, config validation, negative capability guards | **Implemented** |
| Database Migration Tests | `alembic` + PostgreSQL 16 | Upgrade/downgrade integrity against real Postgres | **Configured (requires Docker/Postgres)** |
| Frontend Unit & Component Tests | `vitest`, `@testing-library/react` | Dashboard shell, contract schemas, IST formatting | **Implemented** |
| Static Analysis & Linting | `ruff`, `mypy --strict`, `eslint`, `tsc --noEmit` | Strict typing, formatting, import hygiene | **Implemented** |

## 3. Running Tests Locally

- Backend: `.venv\Scripts\python.exe -m pytest` (Windows) or `.venv/bin/pytest` (Linux/macOS)
- Frontend: `pnpm test`
- Contracts & Typecheck: `pnpm typecheck`
