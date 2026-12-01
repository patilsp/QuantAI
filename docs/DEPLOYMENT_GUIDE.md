# Deployment Guide — Quant AI

## 1. Target Topology

Quant AI deploys via **Docker Compose** on a single Linux VPS (recommended India region for low latency to NSE/DhanHQ in Phase 2+). Kubernetes is explicitly avoided (ADR-008).

### Services Defined in `docker-compose.yml`
- `postgres`: `postgres:16-alpine` with persistent volume and `pg_isready` healthcheck.
- `redis`: `redis:7-alpine` with `redis-cli ping` healthcheck.
- `api`: FastAPI container built from `apps/api/Dockerfile` (`python:3.12-slim` with `tzdata` and `TZ=Asia/Kolkata`).
- `web`: Next.js standalone production container built from `apps/web/Dockerfile` (`node:22-alpine`).

## 2. Local Development Prerequisites

- Node.js `22.14.0` + `pnpm 9.10.0`
- Python `3.12`
- Docker Desktop (with WSL2 on Windows) for PostgreSQL 16 and Redis 7

## 3. Local Startup (With Docker Installed)

```bash
cp .env.example .env
docker compose up -d postgres redis
# Run Alembic migrations
alembic -c apps/api/alembic.ini upgrade head
# Start full stack in Docker
docker compose up --build
```

## 4. Production Hardening Checklist (Before VPS Launch)

- [ ] Replace all placeholder passwords and `QUANT_SESSION_SECRET` with high-entropy secrets.
- [ ] Terminate TLS via reverse proxy (Caddy or Nginx) in front of `web` and `api`.
- [ ] Bind PostgreSQL and Redis ports to loopback/internal Docker network only (never expose `5432` or `6379` publicly).
- [ ] Configure automated encrypted PostgreSQL backups and restore drills.
- [ ] Verify container timezone (`Asia/Kolkata`) and NTP clock sync.
