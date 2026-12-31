"""Ponto de entrada HTTP do credit-service.

Compoe o container de DI, monta os routers e registra os handlers globais
de erro. E a **borda** do servico - unico lugar que conhece FastAPI.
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
from interfaces.http.routers.credito import router as credito_router

logger = logging.getLogger(__name__)

DESCRICAO = """
Apuracao do credito de ICMS sobre imobilizado (CIAP 1/48).

Endpoints:

* `POST /api/v1/credito/{cnpj}/apurar` - apura a competencia.
* `GET /api/v1/credito/{cnpj}/saldo` - saldo apurado na competencia.
* `GET /api/v1/credito/{cnpj}/parcelas` - parcelas apropriadas na competencia.
* `GET /api/v1/credito/{cnpj}/extrato` - extrato de parcelas do periodo.

Rota interna: invocada pelo `processing-worker` via HTTP. Nao exponha
diretamente ao usuario final sem o gateway.
"""


def criar_app(configuracoes: Configuracoes | None = None) -> FastAPI:
    """Monta a aplicacao FastAPI do credit-service."""
    config = configuracoes or obter_configuracoes()
    configurar_logging(config.log_nivel, config.log_formato_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Prepara as dependencias no startup e libera no shutdown."""
        app.state.container = construir_container(config)
        await app.state.container.inicializar()
        logger.info(
            "servico iniciado",
            extra={"servico": config.servico, "ambiente": config.ambiente},
        )
        try:
            yield
        finally:
            await app.state.container.encerrar()
            logger.info("servico encerrado", extra={"servico": config.servico})

    app = FastAPI(
        title="Credito-CIAP - Credit Service",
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
    app.include_router(credito_router)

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
