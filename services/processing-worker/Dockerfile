# syntax=docker/dockerfile:1
# Imagem do processing-worker (Python 3.12 + FastAPI).

FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY shared/contracts /build/shared/contracts
COPY services/processing-worker /build/services/processing-worker

RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install /build/shared/contracts \
    && /opt/venv/bin/pip install /build/services/processing-worker

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:\"

RUN groupadd --system ciap && useradd --system --gid ciap --home /app ciap

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /build/services/processing-worker /app

RUN mkdir -p /app/data && chown -R ciap:ciap /app/data

USER ciap

# O worker nao serve API de dados: a porta expoe apenas os endpoints de saude.
EXPOSE 8010

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8010/health/live')"

CMD ["python", "main.py"]
