"""Fixtures compartilhadas dos testes do auth-service."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from core.config import Configuracoes
from core.container import Container, construir_container
from infrastructure.persistence.models.usuario_model import Base
from infrastructure.persistence.session import criar_engine, criar_session_factory

CHAVE = "chave-de-teste-do-auth"
EMISSOR = "http://localhost:8000/auth-service"
AUDIENCIA = "credito-ciap"


@pytest_asyncio.fixture
async def session_factory(tmp_path: object) -> async_sessionmaker[AsyncSession]:
    """Fabrica de sessoes sobre um banco SQLite temporario."""
    engine = criar_engine(f"sqlite+aiosqlite:///{tmp_path}/test_auth.sqlite")
    async with engine.begin() as conexao:
        await conexao.run_sync(Base.metadata.create_all)
    yield criar_session_factory(engine)
    await engine.dispose()


@pytest_asyncio.fixture
async def container(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[Container]:
    """Container do auth-service apontando para o banco de teste."""
    configuracoes = Configuracoes(
        database_url="sqlite+aiosqlite:///./data/test_auth.sqlite",
        jwt_chave=CHAVE,
        jwt_emissor=EMISSOR,
        jwt_audiencia=AUDIENCIA,
        log_nivel="WARNING",
    )
    conteudo = construir_container(configuracoes, session_factory=session_factory)
    yield conteudo
    await conteudo.encerrar()


@pytest_asyncio.fixture
async def client(container: Container) -> AsyncIterator[AsyncClient]:
    """Cliente HTTP sobre o auth-service, com o container de teste."""
    from main import criar_app

    configuracoes = Configuracoes(
        database_url="sqlite+aiosqlite:///./data/test_auth.sqlite",
        jwt_chave=CHAVE,
        jwt_emissor=EMISSOR,
        jwt_audiencia=AUDIENCIA,
        log_nivel="WARNING",
    )
    app = criar_app(configuracoes)
    app.state.container = container

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://teste") as http:
        yield http
