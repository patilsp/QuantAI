# GitHub Copilot Instructions — Quant AI

Follow the rules in `AGENTS.md` and `docs/00_CANONICAL_DECISIONS.md`.

## Core Constraints
- Private trading intelligence platform for NIFTY and BANKNIFTY intraday options buying (CE/PE) only.
- NEVER generate live order-placement code, broker execution endpoints, or public user registration routes.
- NEVER hardcode credentials, API keys, or DhanHQ tokens.
- NEVER represent missing financial/market data as `0` — use `None` / `null`.
- Use `Decimal` (Python) and `NUMERIC` (PostgreSQL) for money and prices; never `float`.
- Store all timestamps in UTC (`timestamptz`); convert to `Asia/Kolkata` only at presentation boundaries.

## Code Standards
- **Python 3.12:** Strict typing (`mypy --strict`), `ruff` formatting/linting, `pytest` + `hypothesis` tests. Keep `packages/quant-core` pure (no network/DB/Redis/LLM imports).
- **TypeScript:** Strict mode, Zod schemas in `packages/api-contracts`, typed API client in `apps/web/src/lib/api-client.ts`, no `any` in domain code.
- **API:** Prefix routes with `/api/v1`, return canonical error envelopes with `request_id` and `code`.
