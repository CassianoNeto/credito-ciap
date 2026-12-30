# syntax=docker/dockerfile:1
# Imagem do ingestion-service (Python 3.12 + FastAPI).

FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY shared/contracts /build/shared/contracts
COPY services/ingestion-service /build/services/ingestion-service

RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install /build/shared/contracts \
    && /opt/venv/bin/pip install /build/services/ingestion-service

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN groupadd --system ciap && useradd --system --gid ciap --home /app ciap

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /build/services/ingestion-service /app

RUN mkdir -p /app/data && chown -R ciap:ciap /app/data

USER ciap

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
