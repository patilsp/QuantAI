# Phase 0 — Master Repository Bootstrap

**Status:** Implemented

## Objectives
- Establish a maintainable, production-minded monorepo (`apps/api`, `apps/web`, `packages/quant-core`, `packages/api-contracts`).
- Create complete architecture, product, security, testing, and deployment documentation.
- Establish AI-ready repository templates (`AGENTS.md`, `CLAUDE.md`, `.github/`).
- Deliver a verified FastAPI backend starter, Next.js App Router dashboard shell, Alembic migration `0001`, Docker Compose stack, and GitHub Actions CI.

## Acceptance Criteria
- [x] Frontend builds, lints, typechecks, and passes unit tests.
- [x] Backend starts, serves `/api/v1/health/live`, `/api/v1/health/ready`, `/api/v1/system/info`, and passes `ruff`, `mypy --strict`, and `pytest`.
- [x] Negative-capability tests assert absence of live order placement and public registration.
- [x] Docker Compose and Alembic migration `0001` are defined and validated (live container execution requires Docker Desktop/WSL2 on host).
- [x] No secrets committed to Git.
