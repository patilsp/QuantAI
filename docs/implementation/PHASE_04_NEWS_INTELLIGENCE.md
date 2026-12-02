# PHASE 04 — News Intelligence

**Phase Status:** `IMPLEMENTED` (`P04-T01`–`P04-T07` implemented & verified)  
**Target Migration(s):** `0005_news_intelligence.py`

---

## 1. Business Objective
Provide timely, deduplicated, source-verified Indian financial and macro news intelligence relevant to `NIFTY` and `BANKNIFTY` (official NSE/BSE/RBI/SEBI announcements, macro releases, and banking/index-heavyweight catalysts) with structured classification, AI summarization, and impact scoring—without rumor amplification or unverified scraping.

## 2. Technical Architecture
- **Pluggable Provider Adapters (`packages/news-adapters/` or `apps/api/src/quant_api/news/adapters/`):** Uniform interface (`NewsProviderAdapter`) supporting official RSS/Atom feeds (RBI press releases, SEBI circulars, NSE/BSE corporate/market announcements) and approved free/owner-configured financial news APIs.
- **Dedicated Worker (`workers/news-ingestion`):** Polls adapters on configured intervals, persists raw payloads, computes deterministic dedupe hashes (canonical URL + normalized title SimHash/SHA-256), verifies source trust tier, classifies instrument relevance, and optionally dispatches bounded AI summarization.
- **Provenance & Immutability:** Every item stores `source_name`, `source_tier` (`official | tier1_wire | secondary`), `source_url`, `published_ts` (UTC), `received_ts` (UTC), and `content_hash`.

## 3. Required Modules
- `workers/news-ingestion/` (`main.py`, `adapters/base.py`, `adapters/official_feeds.py`, `deduper.py`, `classifier.py`, `summarizer.py`)
- `apps/api/src/quant_api/routers/news.py`, `schemas/news.py`, `db/models_news.py`
- `packages/api-contracts/src/news.ts`
- `apps/web/src/app/news/page.tsx`, `apps/web/src/components/news/`

## 4. Database Changes
- **`news_sources`:** `id (UUID)`, `name (VARCHAR(120) UNIQUE)`, `source_tier (VARCHAR(24) CHECK IN ('official','tier1_wire','secondary'))`, `base_url (TEXT)`, `enabled (BOOLEAN NOT NULL DEFAULT true)`, `poll_interval_sec (INTEGER > 0)`.
- **`news_items`:** `id (UUID)`, `source_id (UUID FK news_sources.id)`, `dedupe_key (VARCHAR(64) UNIQUE NOT NULL)`, `title (TEXT NOT NULL)`, `source_url (TEXT NOT NULL)`, `raw_payload_json (JSONB NOT NULL)`, `published_ts (TIMESTAMPTZ NULL)`, `received_ts (TIMESTAMPTZ NOT NULL)`, `instruments (TEXT[] NOT NULL)`, `category (VARCHAR(32))`, `impact_level (VARCHAR(16) CHECK IN ('high','medium','low','unknown'))`, `verification_status (VARCHAR(24) CHECK IN ('verified_official','corroborated','unverified'))`, `ai_summary (TEXT NULL)`, `ai_model (VARCHAR(64) NULL)`, `schema_version (INTEGER > 0)`.

## 5. API Contracts (`/api/v1`)
- `GET /api/v1/news` — Cursor-paginated feed filterable by `instrument` (`NIFTY`/`BANKNIFTY`), `impact_level`, `source_tier`, `verification_status`, and UTC time window.
- `GET /api/v1/news/{news_id}` — Full provenance, deduplicated cluster references, and AI summary (if generated).
- `GET /api/v1/news/sources` & `PATCH /api/v1/admin/news/sources/{id}` (`owner_admin`) — Enable/disable approved news adapters.

## 6. Frontend Screens
- **News Intelligence Workspace (`/news`):** Filterable feed with source trust-tier badges (`Official`, `Tier-1`), impact tags, UTC/IST timestamps (showing publish lag), expandable AI summary with explicit "AI Summary — Verify Source" disclaimer, and direct link to original source.

## 7. Background Workers
- `workers/news-ingestion`: Periodic polling, deduplication, deterministic keyword/entity classification (`RBI`, `HDFCBANK`, `ICICIBANK`, `RELIANCE`, `NIFTY`, `BANKNIFTY`), and bounded async AI summarization queue.

## 8. External Integrations
- Official public feeds: RBI press releases, SEBI updates, NSE/BSE announcement feeds (exact feed URLs verified before enabling; no fragile scraping or unauthorized paywall bypass).
- Optional owner-configured LLM provider API for summarization (strictly bounded, no secrets in prompt, degrades cleanly to `ai_summary=null` when disabled or unavailable).

## 9. Security Considerations
- Strict URL scheme validation (`https://` only) and HTML sanitization before rendering any headline/snippet in frontend (XSS prevention).
- Prompt-injection defense: untrusted news text is wrapped in clear data delimiters and AI output is validated against a strict JSON schema (`summary`, `impact_rationale`, `uncertainty_note`) with zero tool access.
- No broker credentials or user PII ever passed to the summarization pipeline.

## 10. Failure Scenarios
- **News provider outage or malformed XML/JSON:** Adapter isolates failure per source, logs structured warning, and continues polling healthy sources.
- **Duplicate syndication across feeds:** Deterministic dedupe key collapses duplicates and increments corroboration count rather than spamming the feed.
- **LLM API timeout/quota exhaustion:** Item still publishes immediately with `ai_summary=null` and deterministic classification intact.

## 11. Testing Requirements
- Fixture-based adapter tests for official RSS/JSON feeds and malformed payloads.
- Deduplication tests verifying identical and near-duplicate headlines collapse idempotently.
- XSS/sanitization tests and prompt-injection schema-validation tests.
- API cursor-pagination and RBAC tests.

## 12. Acceptance Criteria
- Approved official sources ingest with full provenance (`published_ts`, `received_ts`, `source_url`, `source_tier`).
- Duplicate articles never create duplicate rows (`dedupe_key` unique constraint).
- News ingestion continues unaffected if AI summarization is disabled or offline.

## 13. Dependencies on Previous Phases
- Hard dependency on **Phase 1** (RBAC, audit) and **Phase 2** (canonical instrument mapping/clock).

## 14. Estimated Complexity
- **Medium-High** (7–9 engineering days).

## 15. Explicit Exclusions
- No paid news terminal integrations without explicit owner approval.
- No autonomous trading triggers based on news sentiment.

---

## Task Backlog

| Task ID | Title | Priority | Dependencies | Acceptance Criteria | Status |
| --- | --- | --- | --- | --- | --- |
| `P04-T01` | Alembic migration `0005` (`news_sources`, `news_items`) | P0 | Phase 1 | Upgrade/downgrade passes; unique `dedupe_key` and enum checks enforced | `IMPLEMENTED` |
| `P04-T02` | `NewsProviderAdapter` interface & official RSS/announcement adapters (RBI/SEBI/NSE) | P0 | `P04-T01` | Fixture tests pass; HTTPS-only validation; isolated per-source error handling | `IMPLEMENTED` |
| `P04-T03` | Deterministic deduplication engine & source verification tiering | P0 | `P04-T02` | Idempotent ingestion; corroborated items link cleanly without duplicate rows | `IMPLEMENTED` |
| `P04-T04` | Deterministic instrument/category classifier (`NIFTY`, `BANKNIFTY`, macro, banking) | P0 | `P04-T03` | Unit tests verify tagging accuracy and `unknown` fallback | `IMPLEMENTED` |
| `P04-T05` | Bounded AI summarizer & impact assessor (schema-validated, injection-hardened) | P1 | `P04-T04` | Graceful fallback to `ai_summary=null` when LLM unavailable; zero tool access | `IMPLEMENTED` |
| `P04-T06` | News REST API (`/api/v1/news`, `/sources`) + Zod contracts | P0 | `P04-T04` | Cursor pagination, filtering, and RBAC tests pass | `IMPLEMENTED` |
| `P04-T07` | Frontend News Intelligence Workspace (`/news`) | P1 | `P04-T06` | Sanitized rendering, trust-tier badges, IST timestamps, Vitest + build pass | `IMPLEMENTED` |
