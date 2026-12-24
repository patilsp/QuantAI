.PHONY: help api-dev web-dev test-api test-web lint-api lint-web migrate-up docker-up docker-down

help:
	@echo "Quant AI Developer Targets:"
	@echo "  make api-dev      - Start FastAPI backend on http://localhost:8000"
	@echo "  make web-dev      - Start Next.js frontend on http://localhost:3000"
	@echo "  make test-api     - Run pytest suite"
	@echo "  make lint-api     - Run ruff and mypy --strict"
	@echo "  make test-web     - Run frontend Vitest suite"
	@echo "  make lint-web     - Run ESLint and TypeScript typecheck"
	@echo "  make migrate-up   - Run Alembic migrations to head"
	@echo "  make docker-up    - Start PostgreSQL, Redis, API, and Web via Docker Compose"
	@echo "  make docker-down  - Stop Docker Compose services"

api-dev:
	uvicorn quant_api.main:app --reload --host 127.0.0.1 --port 8000

web-dev:
	pnpm dev:web

test-api:
	pytest

lint-api:
	ruff check apps/api packages/quant-core packages/broker-dhan packages/ai-runtime workers
	ruff format --check apps/api packages/quant-core packages/broker-dhan packages/ai-runtime workers
	mypy --strict apps/api/src packages/quant-core/src packages/broker-dhan/src packages/ai-runtime/src

test-web:
	pnpm test

lint-web:
	pnpm lint
	pnpm typecheck

migrate-up:
	alembic -c apps/api/alembic.ini upgrade head

docker-up:
	docker compose up --build

docker-down:
	docker compose down

worker-market-data:
	python workers/market-data/main.py
