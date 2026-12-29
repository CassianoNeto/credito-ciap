"""Endpoints de saude do worker.

O worker nao expoe dados de negocio: apenas o estado do processo, para o
`docker compose` e o monitor decidirem se o container esta saudevel.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI

from core.config import Configuracoes
from core.container import Container

logger = logging.getLogger(__name__)


def criar_app_saude(config: Configuracoes, container: Container) -> FastAPI:
    """Monta o app HTTP de saude do worker."""
    app = FastAPI(
        title="Credito-CIAP - Processing Worker",
        description="Endpoints de saude do worker assincrono.",
        version="0.1.0",
    )

    @app.get("/health/live", tags=["saude"])
    async def health_live() -> dict[str, object]:
        """Processo vivo."""
        return {"status": "ok", "servico": config.servico}

    @app.get("/health/ready", tags=["saude"])
    async def health_ready() -> dict[str, object]:
        """Pronto para consumir jobs (Redis responde?)."""
        await container.redis.ping()
        return {"status": "ok", "servico": config.servico, "redis": "ok"}

    return app
