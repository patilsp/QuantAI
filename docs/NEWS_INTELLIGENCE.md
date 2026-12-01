# News Intelligence — Quant AI

## 1. Status

- **Implemented (Phase 0):** Placeholder shell page (`apps/web/src/app/news/page.tsx`) with no fabricated headlines.
- **Planned (Phase 3):** Dedicated `news-ingestion` worker, PostgreSQL persistence, deduplication, and relevance tagging for Indian markets.

## 2. Planned Capabilities (Phase 3)

- **Sources:** Official exchanges (NSE/BSE circulars), RBI/SEBI announcements, macro calendars, and verified Indian financial RSS/API feeds (no unauthorized scraping or paid APIs without explicit owner approval).
- **Immutability & Provenance:** Every ingested item preserves `source`, `source_url`, `published_ts` (UTC), `received_ts` (UTC), raw payload hash, and `schema_version`.
- **Idempotent Deduplication:** Deterministic dedupe key derived from normalized source + canonical URL/title hash.
- **Tagging:** Categorization against `NIFTY`, `BANKNIFTY`, macro/RBI policy, banking sector, and index heavyweights, clearly marking unverified or delayed items.
