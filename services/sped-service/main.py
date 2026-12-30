"""Ponto de entrada HTTP do sped-service.

Scaffold: a estrutura de camadas esta pronta; os casos de uso de dominio ainda
nao foram implementados. Ver `docs/architecture/` e as regras do projeto.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import Configuracoes, obter_configuracoes
from core.logging_config import configurar_logging

logger = logging.getLogger(__name__)

DESCRICAO = """
Parse e persistencia do SPED Fiscal (Bloco G / CIAP).

Estado: scaffold. A API de dominio sera adicionada conforme o contrato em
`shared/contracts/`.
"""


def criar_app(configuracoes: Configuracoes | None = None) -> FastAPI:
    """Monta a aplicacao FastAPI do servico."""
    config = configuracoes or obter_configuracoes()
    configurar_logging(config.log_nivel, config.log_formato_json)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        """Prepara as dependencias no startup e libera no shutdown."""
        logger.info(
            "servico iniciado",
            extra={"servico": config.servico, "ambiente": config.ambiente},
        )
        yield
        logger.info("servico encerrado", extra={"servico": config.servico})

    app = FastAPI(
        title="Credito-CIAP - sped-service",
        description=DESCRICAO,
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origens,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health/live", tags=["saude"])
    async def health_live() -> dict[str, str]:
        """Processo vivo. Nao acessa dependencias externas."""
        return {"status": "ok", "servico": config.servico}

    @app.get("/health/ready", tags=["saude"])
    async def health_ready() -> dict[str, str]:
        """Servico pronto para receber requisicoes."""
        return {"status": "ok", "servico": config.servico}

    return app


app = criar_app()
