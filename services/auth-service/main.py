"""Ponto de entrada do auth-service.

Composicao da aplicacao: container de DI, rotas OAuth e bootstrap do
usuario administrador. E a **borda** do servico — unico lugar que conhece
FastAPI e SQLAlchemy.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import Configuracoes, obter_configuracoes
from core.container import Container, construir_container
from core.errors import registrar_handlers
from core.logging_config import configurar_logging
from domain.entities.usuario import Usuario
from infrastructure.persistence.models.usuario_model import Base
from interfaces.http.routers.oauth import router as oauth_router

logger = logging.getLogger(__name__)

DESCRICAO = """
Emissao de tokens de acesso (formato OIDC) e controle de papeis e escopo de
carteira do escritorio de contabilidade.

O `api-gateway` e o unico ponto que **valida** o token; este servico apenas
o emite e o revoga.
"""


async def _criar_tabelas(container: Container) -> None:
    """Cria o schema do banco (MVP: Alembic ainda nao aplicado)."""
    async with container.engine.begin() as conexao:
        await conexao.run_sync(Base.metadata.create_all)


async def _bootstrap_admin(container: Container, config: Configuracoes) -> None:
    """Cria o usuario administrador inicial, se configurado e ainda inexistente."""
    if not config.admin_usuario or not config.admin_senha:
        return

    existente = await container.repositorio_usuario.obter_por_usuario(config.admin_usuario)
    if existente is not None:
        return

    await container.registrar_usuario.execute(
        Usuario(
            id=str(uuid4()),
            usuario=config.admin_usuario,
            nome=config.admin_nome,
            hash_senha="",
            papeis=frozenset({"ADMIN"}),
            carteira_cnpjs=None,
        ),
        senha=config.admin_senha,
    )
    logger.info("usuario administrador criado", extra={"usuario": config.admin_usuario})


def criar_app(configuracoes: Configuracoes | None = None) -> FastAPI:
    """Monta a aplicacao FastAPI do auth-service."""
    config = configuracoes or obter_configuracoes()
    configurar_logging(config.log_nivel, config.log_formato_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Prepara as dependencias no startup e libera no shutdown."""
        container = construir_container(config)
        app.state.container = container
        await _criar_tabelas(container)
        await _bootstrap_admin(container, config)
        logger.info(
            "servico iniciado",
            extra={"servico": config.servico, "ambiente": config.ambiente},
        )
        yield
        await container.encerrar()
        logger.info("servico encerrado", extra={"servico": config.servico})

    app = FastAPI(
        title="Credito-CIAP - Auth Service",
        description=DESCRICAO,
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.configuracoes = config

    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origens,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    registrar_handlers(app)
    app.include_router(oauth_router)

    @app.get("/health/live", tags=["saude"])
    async def health_live() -> dict[str, object]:
        """Processo vivo."""
        return {"status": "ok", "servico": config.servico}

    @app.get("/health/ready", tags=["saude"])
    async def health_ready() -> dict[str, object]:
        """Servico pronto para receber requisicoes."""
        return {"status": "ok", "servico": config.servico}

    return app


app = criar_app()
