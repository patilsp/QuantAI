# CLAUDE.md

Read [AGENTS.md](./AGENTS.md) first — it is the single source of truth for agent rules, boundaries, and workflows in this repository.

## Quick Reference

- **Architecture:** Modular monolith FastAPI backend (`apps/api`), Next.js App Router frontend (`apps/web`), pure Python domain/quant library (`packages/quant-core`), shared Zod API contracts (`packages/api-contracts`).
- **Frozen Decisions:** `docs/00_CANONICAL_DECISIONS.md` and `docs/DECISION_LOG.md`.
- **Implementation Specs:** `docs/implementation/README.md`.
- **Hard Guardrails:** No live order placement, no public signup, no `float` for money, no missing values coerced to `0`, no secrets in Git or LLM prompts, no I/O imports inside `packages/quant-core`.

## Verification Commands

- Backend lint & format: `.venv\Scripts\python.exe -m ruff check apps/api packages/quant-core`
- Backend typecheck: `.venv\Scripts\python.exe -m mypy --strict apps/api/src packages/quant-core/src`
- Backend tests: `.venv\Scripts\python.exe -m pytest`
- Frontend checks: `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build`
