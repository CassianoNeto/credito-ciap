# syntax=docker/dockerfile:1
# Imagem do api-gateway (Python 3.12 + FastAPI).

FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

# Contratos compartilhados primeiro: sao dependencia de build de todos os servicos.
COPY shared/contracts /build/shared/contracts
COPY services/api-gateway /build/services/api-gateway

RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install /build/shared/contracts \
    && /opt/venv/bin/pip install /build/services/api-gateway

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN groupadd --system ciap && useradd --system --gid ciap --home /app ciap

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /build/services/api-gateway /app

USER ciap

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health/live')"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
