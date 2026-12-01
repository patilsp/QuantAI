# Security & Risk Architecture — Quant AI

## 1. Security Baseline

### Implemented (Phase 0 & Phase 1)
- **No Secrets in Git:** `.env` and key files are ignored via `.gitignore`; `.env.example` holds placeholder values only; production config rejects weak/placeholder `QUANT_SESSION_SECRET`, `QUANT_VAULT_MASTER_KEY`, `DATABASE_URL`, and localhost CORS.
- **No Public Registration:** No `/register` or `/signup` endpoint exists; verified by automated governance tests and frontend Login UI tests.
- **No Order Execution Code:** Order-placement routes and `SELL` option-writing enums are absent from the codebase; verified by automated governance tests.
- **Authentication & RBAC (Phase 1):** Owner-provisioned accounts (`provision_owner` CLI + `/api/v1/admin/users`), Argon2id password hashing, opaque CSPRNG server-side session tokens (SHA-256 hashed in `user_sessions` + Redis cache), `HttpOnly; Secure; SameSite=Lax` cookies, CSRF `Origin` validation, Redis/fallback login rate limiting (`429 RATE_LIMITED`), and server-side RBAC (`owner_admin`, `trader`, `viewer`) with per-user capital/profile isolation.
- **Credential Vault (Phase 1):** Fernet (`AES-128-CBC` + `HMAC-SHA256`) envelope encryption in `quant_api.auth.crypto.VaultCipher` backed by `user_credentials_vault`.
- **Safe Error Handling & Auditability:** Sanitized canonical error envelopes with validated `X-Request-Id` correlation and durable `audit_events` writes (committed even on `401`/`403`/`429` security rejections).

### Planned (Phase 2+)
- **Secret Boundary for AI:** Hard redaction and architectural separation ensuring broker credentials, session tokens, and raw account identifiers never enter LLM prompts or agent state.

## 2. Deterministic Risk Architecture (Planned — Phase 5)

- **Deterministic Code Only:** The Risk Guardian is pure Python code in `packages/quant-core` — never an LLM.
- **Non-Bypassable Veto:** Every future trade idea or paper order must pass through the Risk Guardian. No strategy or AI agent can override a `blocked` decision.
- **Initial Capital Configuration:** Default INR 100,000 (configurable per user, stored as `NUMERIC(18, 2)`).
- **Data Freshness Gate:** Stale or unknown market data (`DataQuality != valid`) automatically suppresses setups and blocks risk clearance.
- **Manual Execution Only:** Even after passing deterministic risk checks, the platform produces structured *trade ideas* for human review and manual execution in DhanHQ.
