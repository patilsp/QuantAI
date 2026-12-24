FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Kolkata \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

COPY packages/quant-core/pyproject.toml /app/packages/quant-core/pyproject.toml
COPY packages/quant-core/src /app/packages/quant-core/src
COPY packages/broker-dhan/pyproject.toml /app/packages/broker-dhan/pyproject.toml
COPY packages/broker-dhan/src /app/packages/broker-dhan/src
COPY packages/ai-runtime/pyproject.toml /app/packages/ai-runtime/pyproject.toml
COPY packages/ai-runtime/src /app/packages/ai-runtime/src
COPY apps/api/pyproject.toml /app/apps/api/pyproject.toml
COPY apps/api/src /app/apps/api/src
COPY apps/api/alembic.ini /app/apps/api/alembic.ini
COPY apps/api/alembic /app/apps/api/alembic

RUN pip install --upgrade pip \
    && pip install /app/packages/quant-core /app/packages/broker-dhan /app/packages/ai-runtime /app/apps/api

RUN useradd --create-home --uid 10001 quantai
USER quantai

EXPOSE 8000

CMD ["sh", "-c", "if [ \"${RUN_MIGRATIONS_ON_START:-false}\" = \"true\" ]; then alembic -c /app/apps/api/alembic.ini upgrade head; fi && python -m quant_api.cli.provision_owner --from-env && exec uvicorn quant_api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
