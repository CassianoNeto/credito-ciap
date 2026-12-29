"""Ponto de entrada HTTP do companies-service.

Composicao da aplicacao: aqui o container de DI e construido e as rotas sao
montadas. E a **borda** do servico - unico lugar que conhece FastAPI.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import Configuracoes, obter_configuracoes
from core.container import construir_container
from core.errors import registrar_handlers
from core.logging_config import configurar_logging
from interfaces.http.routers.empresas import router as empresas_router

logger = logging.getLogger(__name__)

DESCRICAO = """
Cadastro das empresas da carteira do escritorio de contabilidade.

Fonte de verdade do CNPJ, razao social, UF, regime tributario e responsavel
por cada empresa que alimenta o processamento do CIAP.
"""


def criar_app(configuracoes: Configuracoes | None = None) -> FastAPI:
    """Monta a aplicacao FastAPI do companies-service."""
    config = configuracoes or obter_configuracoes()
    configurar_logging(config.log_nivel, config.log_formato_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Prepara as dependencias no startup e libera no shutdown."""
        app.state.container = construir_container(config)
        logger.info(
            "servico iniciado",
            extra={"servico": config.servico, "ambiente": config.ambiente},
        )
        yield
        encoder = getattr(app.state.container, "encoder", None)
        if encoder is not None:
            await encoder.dispose()
        logger.info("servico encerrado", extra={"servico": config.servico})

    app = FastAPI(
        title="Credito-CIAP - Companies Service",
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

    registrar_handlers(app)
    app.include_router(empresas_router)

    @app.get("/health/live", tags=["saude"])
    async def health_live() -> dict:
        """Processo vivo. Nao acessa dependencias externas."""
        return {"status": "ok", "servico": config.servico}

    @app.get("/health/ready", tags=["saude"])
    async def health_ready() -> dict:
        """Servico pronto para receber requisicoes."""
        return {"status": "ok", "servico": config.servico}

    return app


app = criar_app()
