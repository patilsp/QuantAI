# PHASE 01 — Platform Foundation

**Phase Status:** `PARTIALLY IMPLEMENTED` (`P01-T01`–`P01-T07` implemented & verified; `P01-T08` live Docker Compose check blocked on dev host until Docker Desktop + WSL2 is installed)  
**Target Migration(s):** `0002_auth_sessions_profiles_and_capital.py`  
**Owner Approval Gate:** Requires Docker Desktop + WSL2 verified on dev host.

---

## 1. Business Objective
Establish secure, private, owner-controlled access for 1 primary owner (`owner_admin`) and up to 2–5 trusted users (`trader`, `viewer`), with strict per-user data isolation, configurable capital defaults (INR 100,000), audit logging, CI/CD verification against real Postgres/Redis, and a frictionless local developer workflow.

## 2. Technical Architecture
- **Authentication (ADR-010):** Server-side opaque session tokens (32+ bytes CSPRNG) stored as SHA-256 hashes in PostgreSQL (`user_sessions`) and cached in Redis for fast revocation; delivered via `HttpOnly; Secure; SameSite=Lax` cookies. Passwords hashed with Argon2id (`argon2-cffi`).
- **Authorization (ADR-014):** FastAPI dependency guards (`require_authenticated`, `require_role(...)`) enforced on every non-health route; per-user ownership checks on profile, capital, and future journal/broker records.
- **Encrypted Secret Storage:** Application-level envelope encryption (Fernet/AES-GCM keyed from env master key) prepared for Phase 2 broker tokens, never logged or returned in API responses.
- **Audit Trail:** Append-only `audit_events` writes for login, logout, failed auth, user provisioning, role changes, and capital updates with `request_id` correlation.

## 3. Required Modules
- `apps/api/src/quant_api/auth/` (`passwords.py`, `sessions.py`, `dependencies.py`, `crypto.py`)
- `apps/api/src/quant_api/routers/auth.py`, `routers/users.py`, `routers/profile.py`
- `apps/api/src/quant_api/cli/` (`provision_owner.py`, `manage_users.py`)
- `apps/api/src/quant_api/schemas/auth.py`, `schemas/users.py`
- `packages/api-contracts/src/auth.ts`, `users.ts`
- `apps/web/src/app/login/page.tsx`, `apps/web/src/app/settings/page.tsx`, `apps/web/src/components/auth/`

## 4. Database Changes
- **`user_sessions`:** `id (UUID)`, `user_id (FK users.id ON DELETE CASCADE)`, `token_hash (VARCHAR(64) UNIQUE)`, `expires_at (TIMESTAMPTZ)`, `revoked_at (TIMESTAMPTZ NULL)`, `ip_address (INET NULL)`, `user_agent (TEXT NULL)`, `created_at (TIMESTAMPTZ)`.
- **`user_profiles`:** `user_id (PK, FK users.id)`, `initial_capital_inr (NUMERIC(18,2) NOT NULL CHECK > 0 DEFAULT 100000.00)`, `timezone (VARCHAR(64) DEFAULT 'Asia/Kolkata')`, `notification_prefs_json (JSONB DEFAULT '{}')`, `updated_at (TIMESTAMPTZ)`.
- **`user_credentials_vault`:** `id (UUID)`, `user_id (FK users.id)`, `provider (VARCHAR(32))`, `ciphertext (BYTEA)`, `key_version (INTEGER > 0)`, `expires_at (TIMESTAMPTZ NULL)`, `updated_at (TIMESTAMPTZ)`.

## 5. API Contracts (`/api/v1`)
- `POST /api/v1/auth/login` — Email + password → sets `HttpOnly` session cookie + returns `{ user, session_expires_at }`.
- `POST /api/v1/auth/logout` — Revokes active session in Postgres + Redis and clears cookie.
- `GET /api/v1/auth/me` — Returns current user, role, status, and profile summary (`401` if unauthenticated).
- `GET /api/v1/admin/users` (`owner_admin` only) — Cursor-paginated user list.
- `POST /api/v1/admin/users` (`owner_admin` only) — Provision trusted user (`trader` / `viewer`) with one-time setup token.
- `PATCH /api/v1/admin/users/{user_id}` (`owner_admin` only) — Update role or status (`active`/`suspended`).
- `GET /api/v1/profile` & `PATCH /api/v1/profile` — Read/update own display name, timezone, and `initial_capital_inr` (`NUMERIC` string).

## 6. Frontend Screens
- **Login Screen (`/login`):** Minimal private sign-in form; zero "Sign Up" or "Create Account" links.
- **Profile & Capital Settings (`/settings`):** Edit own capital configuration (INR) and view role/session info.
- **Owner User Management (`/settings/users`):** Visible only to `owner_admin` for provisioning/suspending 2–5 trusted users.

## 7. Background Workers
- Scheduled lightweight session cleanup job (or startup/periodic purge) removing expired sessions older than 30 days.

## 8. External Integrations
- None (no OAuth, no third-party SaaS auth providers, no billing).

## 9. Security Considerations
- Rate limiting on `POST /api/v1/auth/login` via Redis sliding window (e.g., 5 attempts / 15 min per IP+email).
- Constant-time password verification; generic error message (`INVALID_CREDENTIALS`) preventing account enumeration.
- CSRF protection via `SameSite=Lax` + Origin header verification on mutating requests.
- `test_governance.py` extended to assert no `/register` or `/signup` routes exist.

## 10. Failure Scenarios
- **Redis down during login/auth:** Fall back gracefully to PostgreSQL `user_sessions` lookup and log degraded cache metric.
- **Brute-force attempt:** Redis rate limiter returns `429 RATE_LIMITED` and writes an `auth.rate_limited` audit event.
- **Suspended user with active cookie:** Session validation checks `users.status == 'active'`; immediately revokes and returns `403`.

## 11. Testing Requirements
- Unit tests for Argon2id hashing, token hashing, vault encryption/decryption, and RBAC dependencies.
- Integration tests against PostgreSQL 16 + Redis 7 proving login, logout, session expiry, `viewer` 403 enforcement, and cross-user isolation.
- Alembic `upgrade head` → `downgrade 0001_initial_foundation` → `upgrade head` test in CI.
- Frontend Vitest tests for login validation and role-gated navigation.

## 12. Acceptance Criteria
- Unauthenticated access to any protected route returns `401` with canonical error envelope.
- `viewer` cannot mutate `trader` or `owner_admin` resources (`403`).
- `trader` A cannot read or update `trader` B's profile or capital (`403`/`404`).
- Owner CLI provisions the first `owner_admin` idempotently.
- Full CI passes including online Alembic migrations and live integration tests.

## 13. Dependencies on Previous Phases
- Requires **Phase 0** (`IMPLEMENTED`) and Docker Desktop + WSL2 for local Postgres/Redis verification.

## 14. Estimated Complexity
- **Medium** (5–7 engineering days).

## 15. Explicit Exclusions
- No public self-registration, email marketing, OAuth/SSO, subscription billing, or multi-tenant SaaS organizations.
- No broker integration or trading logic.

---

## Task Backlog

| Task ID | Title | Priority | Dependencies | Acceptance Criteria | Status |
| --- | --- | --- | --- | --- | --- |
| `P01-T01` | Alembic migration `0002` (`user_sessions`, `user_profiles`, `user_credentials_vault`) | P0 | Phase 0 | Upgrade & downgrade pass cleanly on Postgres 16; `NUMERIC(18,2)` capital check enforced | `IMPLEMENTED` (offline SQL + SQLite ORM verified; online Postgres runs in CI/Docker) |
| `P01-T02` | Argon2id password hashing, opaque session manager & Redis cache | P0 | `P01-T01` | Unit + integration tests verify login, revocation, expiry, and Redis fallback | `IMPLEMENTED` |
| `P01-T03` | Auth endpoints (`/login`, `/logout`, `/me`) + Redis login rate limiter | P0 | `P01-T02` | `HttpOnly; Secure; SameSite=Lax` cookie issued; 429 on brute force; audit events logged | `IMPLEMENTED` |
| `P01-T04` | Server-side RBAC dependencies & per-user isolation guards | P0 | `P01-T03` | Tests prove `owner_admin`, `trader`, `viewer` boundaries and cross-user isolation | `IMPLEMENTED` |
| `P01-T05` | Owner CLI (`provision_owner`) & admin user management endpoints | P0 | `P01-T04` | Idempotent CLI provisions owner; admin CRUD works; zero public signup routes | `IMPLEMENTED` |
| `P01-T06` | User profile & configurable INR capital endpoints + envelope encryption vault | P0 | `P01-T04` | Capital persisted as `NUMERIC(18,2)`; vault encrypts/decrypts without leaking plaintext | `IMPLEMENTED` |
| `P01-T07` | Frontend Login, Profile/Capital Settings & Admin User Management pages | P1 | `P01-T05`, `P01-T06` | Authenticated session flow works end-to-end; Vitest + build + lint pass | `IMPLEMENTED` |
| `P01-T08` | Developer experience scripts & Docker Compose full-stack verification | P1 | `P01-T07` | `docker compose up --build` starts healthy Postgres, Redis, API, and Web | `BLOCKED` (Docker Desktop + WSL2 not installed on dev host) |
