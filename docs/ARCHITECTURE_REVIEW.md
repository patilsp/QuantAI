# Architecture Review & Documentation Audit — Quant AI

**Review Date:** 2026-12-01  
**Reviewer Role:** Independent Principal Quant Architect & Senior Software Engineering Reviewer  
**Scope:** Full post-bootstrap audit of `apps/api`, `apps/web`, `packages/quant-core`, `packages/api-contracts`, PostgreSQL/Alembic migrations, Redis, Docker Compose, GitHub Actions CI, security posture, and `docs/`.

---

## 1. Executive Verdict

The Phase 0 bootstrap establishes a clean, well-typed monorepo with strong negative-capability tests (`test_governance.py`) and clear separation between `apps/api`, `apps/web`, `packages/quant-core`, and `packages/api-contracts`. However, an independent line-by-line review uncovered **0 CRITICAL**, **5 HIGH**, **6 MEDIUM**, and **3 LOW** findings across security, database migrations, Docker/UTC discipline, frontend data integrity, and cross-document consistency.

All starter-kit-scoped **HIGH**, **MEDIUM**, and **LOW** implementation defects have been remediated in this review cycle (status tracked per finding below). Three architectural decisions affecting Phase 1–4 are flagged for explicit owner approval in Section 5.

---

## 2. Classified Findings

### CRITICAL
*None identified.* No live order-placement routes, public registration endpoints, committed secrets, or floating-point financial columns exist in the repository.

---

### HIGH Findings

#### H-01 — Production Secret & Database Credential Validation Missing (`apps/api/src/quant_api/config.py`)
- **Severity:** HIGH (Security / Secret Management)
- **Evidence:** The module docstring claimed *"Missing production secrets are rejected at startup,"* yet `Settings` had no `@model_validator` enforcing this. Running with `QUANT_ENV=production` silently accepted the placeholder `quant_session_secret` (`dev-only-unsigned-placeholder-replace-in-env`) and placeholder `database_url` (`change_me_local_only`).
- **Status:** **Fixed in this review.** Added `@model_validator(mode="after")` rejecting placeholder/short (<32 char) session secrets, placeholder database URLs, and localhost CORS origins when `quant_env == "production"`, backed by unit tests in `apps/api/tests/test_config.py`.

#### H-02 — Raw Exception Strings Leaked by Unauthenticated `/api/v1/health/ready` (`apps/api/src/quant_api/routers/health.py`, `db/session.py`, `cache/redis.py`)
- **Severity:** HIGH (Security / Information Disclosure)
- **Evidence:** `DatabaseManager.ping()` and `RedisManager.ping()` returned raw `str(exc)` directly to `/api/v1/health/ready`, which exposed internal hostnames, ports, or driver error text to unauthenticated callers.
- **Status:** **Fixed in this review.** Exceptions are logged server-side via `structlog` while the HTTP response returns a sanitized error code (`"postgres_unreachable"` / `"redis_unreachable"`) in production and avoids echoing connection strings.

#### H-03 — Double-Prefixed Constraint Names & Redundant Unique Index in Migration `0001` (`apps/api/alembic/versions/0001_initial_foundation.py`, `apps/api/src/quant_api/db/models.py`)
- **Severity:** HIGH (PostgreSQL Schema & Migration Quality)
- **Evidence:**
  1. `alembic upgrade head --sql` emitted `ck_users_ck_users_users_role_valid` and `ck_users_ck_users_users_status_valid` because `0001_initial_foundation.py` passed already-prefixed names into a `MetaData` with `ck_%(table_name)s_%(constraint_name)s`.
  2. `users.email` created **both** `uq_users_email` (`UNIQUE`) and `ix_users_email` (`CREATE UNIQUE INDEX`) — two redundant unique B-tree indexes on the same column.
- **Status:** **Fixed in this review.** Standardized `CheckConstraint` names (`role_valid`, `status_valid`), removed the redundant index, added `schema_version > 0` check on `audit_events`, and verified clean DDL via `alembic upgrade head --sql`.

#### H-04 — Hardcoded Fallback Values Displayed When API Is Offline (`apps/web/src/app/page.tsx`)
- **Severity:** HIGH (Data Integrity / No Fabricated Data)
- **Evidence:** Lines 92 and 104 rendered `"₹1,00,000"` and `"NIFTY / BANKNIFTY"` whenever `systemInfo` was undefined/offline, directly contradicting the rule against hardcoded or fabricated fallback data.
- **Status:** **Fixed in this review.** Replaced hardcoded fallbacks with `"—"` when `systemInfo` is unavailable, and surfaced an explicit offline status indicator.

#### H-05 — Architectural Contradiction on DhanHQ Adapter Location (`docs/00_CANONICAL_DECISIONS.md` ADR-003 vs. Pure `quant-core` Invariant)
- **Severity:** HIGH (Module Boundaries / DhanHQ Integration)
- **Evidence:** ADR-003 states *"All Dhan code lives in `quant_core/brokers/dhan/`"*, while §6.3, `AGENTS.md`, and `test_governance.py` strictly prohibit `packages/quant-core` from importing `httpx`, `requests`, `redis`, or any network/I/O library. Placing DhanHQ HTTP/WebSocket code inside `packages/quant-core` would break `test_governance.py` in Phase 2.
- **Status:** **Documented & Clarified.** Updated `docs/DHAN_INTEGRATION.md` and `docs/DECISION_LOG.md` (proposed ADR-022) to isolate DhanHQ I/O under `packages/broker-dhan/` (or `apps/api/src/quant_api/brokers/dhan/`) while keeping `packages/quant-core` 100% pure. Requires owner sign-off to formally amend ADR-003.

---

### MEDIUM Findings

#### M-01 — Unsanitized `X-Request-Id` Header Injection & DB Truncation Risk (`apps/api/src/quant_api/main.py`)
- **Severity:** MEDIUM (Security / Logging / DB Integrity)
- **Evidence:** Incoming `X-Request-Id` headers were accepted verbatim without length or character validation, enabling log forging or exceeding `audit_events.request_id` (`VARCHAR(64)`).
- **Status:** **Fixed in this review.** Enforced `^[A-Za-z0-9._-]{1,64}$` validation; invalid or missing values are replaced with a fresh `uuid7()`. Added regression test in `apps/api/tests/test_errors.py`.

#### M-02 — PostgreSQL Container Timezone Set to `Asia/Kolkata` Instead of `UTC` (`docker-compose.yml`)
- **Severity:** MEDIUM (Database / ADR-012 Compliance)
- **Evidence:** `docker-compose.yml` set `TZ: Asia/Kolkata` on the `postgres` service, violating ADR-012 (*"Store UTC, display IST"*).
- **Status:** **Fixed in this review.** Changed `postgres` container timezone to `TZ: UTC` and `PGTZ: UTC`, while keeping `Asia/Kolkata` on `api` and `web` presentation layers. Also parameterized `QUANT_CORS_ORIGINS` via `${QUANT_CORS_ORIGINS:-["http://localhost:3000"]}`.

#### M-03 — Missing `.dockerignore` Risking `.env` / `.venv` / `node_modules` Context Leakage
- **Severity:** MEDIUM (Docker / Security)
- **Evidence:** Both Dockerfiles build with `context: .`, but no `.dockerignore` existed at the repository root.
- **Status:** **Fixed in this review.** Added root `.dockerignore` excluding `.git`, `.env*`, `.venv`, `node_modules`, `.next`, caches, and local data directories.

#### M-04 — Sequential, Un-Timed Readiness Probes & Wrong Type Annotation (`apps/api/src/quant_api/routers/health.py`, `db/session.py`)
- **Severity:** MEDIUM (Reliability / Typing)
- **Evidence:** `DatabaseManager.ping()` had no `asyncio.wait_for` timeout, `readiness()` awaited Postgres and Redis sequentially instead of concurrently (`asyncio.gather`), and `health.py` annotated `clock: SystemClock` instead of `MarketClock`.
- **Status:** **Fixed in this review.** Added a 2.0s timeout on `DatabaseManager.ping()`, parallelized pings with `asyncio.gather`, and fixed type annotations to `MarketClock`.

#### M-05 — Frontend API Client Missing Timeout, Cookie Credentials, and Structured Error Parsing (`apps/web/src/lib/api-client.ts`)
- **Severity:** MEDIUM (Frontend/Backend Contract & Phase 1 Readiness)
- **Evidence:** `fetchJson` omitted `credentials: "include"` (required for Phase 1 `HttpOnly` session cookies per ADR-010), omitted a request timeout, and ignored `ErrorEnvelopeSchema` on error responses.
- **Status:** **Fixed in this review.** Added `credentials: "include"`, 10s `AbortSignal.timeout`, and structured `ApiClientError` parsing `ErrorEnvelopeSchema`.

#### M-06 — CI Runs Postgres/Redis Containers Without Exercising Live Readiness Integration Test (`.github/workflows/ci.yml`)
- **Severity:** MEDIUM (Testing & CI)
- **Evidence:** `ci.yml` started Postgres 16 and Redis 7 containers and ran Alembic migrations, but `pytest` only ran stubbed unit tests and `pg_isready` omitted `-U quantai -d quantai_test`.
- **Status:** **Fixed in this review.** Added an opt-in live readiness integration test (`QUANT_RUN_INTEGRATION_TESTS=1`) in `apps/api/tests/test_integration_ready.py`, enabled it in `ci.yml`, and updated the `pg_isready` healthcheck flags.

---

### LOW Findings

#### L-01 — Module-Import Side Effects & OpenTelemetry Provider Re-Init (`apps/api/src/quant_api/main.py`, `telemetry.py`)
- **Severity:** LOW (Maintainability / Test Hygiene)
- **Evidence:** Calling `create_app()` repeatedly in tests re-invoked `trace.set_tracer_provider(...)` (triggering OTel override warnings), and importing `quant_api.main` eagerly instantiated a module-level `app` with live engine/Redis pools.
- **Status:** **Fixed in this review.** Guarded `configure_telemetry` against duplicate provider registration and moved `create_app()` into `quant_api/factory.py` while keeping `quant_api/main.py` as the thin ASGI entrypoint (`app = create_app()`).

#### L-02 — Documentation Status Drift (`docs/DEVELOPMENT_ROADMAP.md`)
- **Severity:** LOW (Documentation Accuracy)
- **Evidence:** `DEVELOPMENT_ROADMAP.md` still listed Phase 0 as *"In Progress / Completing"*.
- **Status:** **Fixed in this review.** Updated to *"Implemented (Reviewed & Hardened)"*.

#### L-03 — Heavy Quantitative Libraries in Core Runtime Image Before Phase 4 (`packages/quant-core/pyproject.toml`)
- **Severity:** LOW (Dependency Footprint / Image Size)
- **Evidence:** `numpy`, `polars`, and `scipy` are installed in the base `quant-core` package (~120 MB+) before Phase 4 analytics are implemented.
- **Status:** **Retained intentionally** per the starter kit technology baseline so compatibility is verified from day one; documented as an optional split (`quant-core[analytics]`) for owner decision if slimmer API images are desired later.

---

## 3. Future-Phase Architecture Readiness Assessment

| Future Capability | Ready? | Assessment & Required Next Steps |
| --- | --- | --- |
| **Market Data Collection (Phase 2)** | **Ready (with ADR-022)** | Separate `workers/` topology and Redis/Parquet split are sound. Resolve H-05 by placing the DhanHQ v2 I/O adapter in `packages/broker-dhan/` rather than `packages/quant-core/`. |
| **News Ingestion (Phase 3)** | **Ready** | Modular monolith + Postgres JSONB/dedupe keys + `audit_events` pattern supports idempotent news ingestion cleanly. |
| **Options Analytics (Phase 4)** | **Ready** | `packages/quant-core/src/quant_core/analytics/` is isolated with NumPy, Polars, SciPy, and Hypothesis already verified and protected by no-I/O AST governance tests. |
| **Smart Alerts (Phase 3)** | **Ready** | Canonical enums (`AlertSeverity`, `AlertStatus`, `DeliveryChannel`, `DataQuality`) and Redis client are in place for deterministic evaluation and cooldowns. |
| **AI Agents (Phase 5)** | **Ready** | `AssessmentVerdict` excludes execution verbs, secret boundaries are enforced, and LangGraph is intentionally deferred behind `AgentRuntime` until Phase 5. |
| **Research Experiments (Phase 6)** | **Ready** | Polars + immutable Parquet design fits cleanly without prematurely introducing TimescaleDB or ClickHouse. |
| **Paper Trading (Phase 6)** | **Ready** | `Side.BUY` and `ProductType.INTRADAY` enums + `Decimal`/`NUMERIC` precision rules prevent writing/float bugs before paper ledger implementation. |
| **Multiple Trusted Users (2–5)** | **Ready** | `users` table with `Role` (`owner_admin`, `trader`, `viewer`), `UserStatus`, `audit_events.actor_user_id`, and `credentials: "include"` in `api-client.ts` prepare directly for Phase 1 sessions & RBAC. |

---

## 4. Remaining Risks

1. **Host Docker / WSL2 Absence:** Live `docker compose up`, online PostgreSQL 16 migrations, and live Redis 7 readiness remain unexecuted on the Windows dev host until Docker Desktop + WSL2 is installed (covered automatically in GitHub Actions CI once pushed).
2. **DhanHQ API v2 Entitlements Unverified:** Rate limits, option chain latency, and intraday historical candle depth remain open items in `docs/00_CANONICAL_DECISIONS.md` §9 (V1–V5) and must be verified before Phase 2 implementation.
3. **`ruff.exe` Sandbox Restriction:** `ruff` cannot spawn inside the restricted Windows sandbox (`WinError 5`), though it is configured in `pyproject.toml` and enforced in `.github/workflows/ci.yml`.

---

## 5. Architecture Decisions Requiring Owner Approval

1. **ADR-022 (Proposed) — DhanHQ Adapter Package Location:** Formally amend ADR-003 to place DhanHQ API v2 HTTP/WebSocket I/O code in `packages/broker-dhan/` (or `apps/api/src/quant_api/brokers/dhan/`) rather than `packages/quant-core/brokers/dhan/`, preserving the strict no-I/O invariant of `packages/quant-core`.
2. **Quant Dependency Packaging:** Confirm whether to keep `numpy`/`polars`/`scipy` in the base `quant-core` dependencies (current) or split them into `quant-core[analytics]` to shrink the `apps/api` Docker image until Phase 4.
3. **VPS Hosting & Remote Git Bootstrap:** Confirm GitHub remote history (empty vs. existing) and target India-region VPS provider before starting Phase 1 live deployment drills.
