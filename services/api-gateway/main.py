"""Ponto de entrada do api-gateway.

Responsabilidades:
- validar o JWT e resolver a identidade (papel + escopo de CNPJ);
- injetar a identidade nos headers repassados aos microsservicos;
- encaminhar as rotas para o servico dono de cada recurso;
- expor os endpoints de saude do proprio gateway.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from application.dto.proxy_dto import Destino
from core.config import Configuracoes, obter_configuracoes
from core.container import construir_container
from core.errors import registrar_handlers
from core.logging_config import configurar_logging
from interfaces.http.routers.proxy import RotaProxy, criar_router_proxy

logger = logging.getLogger(__name__)

TODOS = ("ADMIN", "CONTADOR", "ANALISTA", "AUDITOR")
LEITURA = ("ADMIN", "CONTADOR", "ANALISTA", "AUDITOR")
ESCRITA_OPERACIONAL = ("ADMIN", "CONTADOR")
ESCRITA_ADMIN = ("ADMIN",)


def rotas_publicas(config: Configuracoes) -> list[RotaProxy]:
    """Mapeia as rotas publicas do gateway para os servicos donos do recurso."""
    return [
        RotaProxy(
            destino=Destino("/api/v1/empresas", config.companies_service_url),
            papeis_leitura=LEITURA,
            papeis_escrita=ESCRITA_OPERACIONAL,
        ),
        RotaProxy(
            destino=Destino("/api/v1/ingestao", config.ingestion_service_url),
            papeis_leitura=ESCRITA_OPERACIONAL,
            papeis_escrita=ESCRITA_OPERACIONAL,
        ),
        RotaProxy(
            destino=Destino("/api/v1/analitica", config.analytics_service_url),
            papeis_leitura=LEITURA,
            papeis_escrita=ESCRITA_ADMIN,
        ),
        RotaProxy(
            destino=Destino("/api/v1/processamento", config.analytics_service_url),
            papeis_leitura=TODOS,
            papeis_escrita=ESCRITA_ADMIN,
        ),
        RotaProxy(
            destino=Destino("/api/v1/credito", config.credit_service_url),
            papeis_leitura=LEITURA,
            papeis_escrita=ESCRITA_ADMIN,
        ),
        RotaProxy(
            destino=Destino("/api/v1/cruzamento", config.matching_service_url),
            papeis_leitura=LEITURA,
            papeis_escrita=ESCRITA_ADMIN,
        ),
        RotaProxy(
            destino=Destino("/api/v1/sped", config.sped_service_url),
            papeis_leitura=LEITURA,
            papeis_escrita=ESCRITA_ADMIN,
        ),
        RotaProxy(
            destino=Destino("/api/v1/xml", config.xml_service_url),
            papeis_leitura=LEITURA,
            papeis_escrita=ESCRITA_ADMIN,
        ),
        RotaProxy(
            destino=Destino("/api/v1/notificacoes", config.notification_service_url),
            papeis_leitura=LEITURA,
            papeis_escrita=ESCRITA_ADMIN,
        ),
        RotaProxy(
            destino=Destino("/oauth", config.auth_service_url),
            papeis_leitura=(),
            papeis_escrita=(),
            publica=True,
        ),
    ]


def criar_app(configuracoes: Configuracoes | None = None) -> FastAPI:
    """Monta a aplicacao FastAPI do gateway."""
    config = configuracoes or obter_configuracoes()
    configurar_logging(config.log_nivel, config.log_formato_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Prepara as dependencias no startup e libera no shutdown."""
        logger.info(
            "gateway iniciado",
            extra={"servico": config.servico, "ambiente": config.ambiente},
        )
        yield
        await app.state.container.encerrar()
        logger.info("gateway encerrado", extra={"servico": config.servico})

    app = FastAPI(
        title="Credito-CIAP - API Gateway",
        description="Ponto de entrada: autenticacao, RBAC, escopo por CNPJ e roteamento.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.configuracoes = config
    app.state.container = construir_container(config)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origens,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    registrar_handlers(app)

    # Rotas recursos -> servico dono. O prefixo publico e o mesmo do destino.
    for rota in rotas_publicas(config):
        app.include_router(criar_router_proxy(rota))

    @app.get("/health/live", tags=["saude"])
    async def health_live() -> dict:
        """Processo vivo."""
        return {"status": "ok", "servico": config.servico}

    @app.get("/health/ready", tags=["saude"])
    async def health_ready() -> dict:
        """Servico pronto para receber requisicoes."""
        return {"status": "ok", "servico": config.servico}

    @app.get("/health/services", tags=["saude"])
    async def health_services() -> dict:
        """Servicos a jusante registrados no gateway."""
        return {
            "auth": config.auth_service_url,
            "companies": config.companies_service_url,
            "ingestion": config.ingestion_service_url,
            "analytics": config.analytics_service_url,
            "credit": config.credit_service_url,
            "matching": config.matching_service_url,
            "sped": config.sped_service_url,
            "xml": config.xml_service_url,
            "notifications": config.notification_service_url,
        }

    @app.get("/api/v1/saude", tags=["saude"])
    async def saude_publica() -> dict:
        """Endpoint publico (sem autenticacao) para smoke test."""
        return {"status": "ok"}

    return app


config = obter_configuracoes()
app = criar_app(config)
