"""Fixtures compartilhadas dos testes do companies-service."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import date

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from core.config import Configuracoes
from core.container import construir_container
from infrastructure.persistence.models.empresa_model import Base
from infrastructure.persistence.session import criar_engine, criar_session_factory


@pytest.fixture
def data_referencia() -> date:
    """Data de referencia para os testes, fixa para manter determinismo."""
    return date(2026, 12, 29)


@pytest_asyncio.fixture
async def session_factory(tmp_path: object) -> async_sessionmaker[AsyncSession]:
    """Fabrica de sessoes sobre um banco SQLite temporario."""
    engine = criar_engine(f"sqlite+aiosqlite:///{tmp_path}/test_companies.sqlite")
    async with engine.begin() as conexao:
        await conexao.run_sync(Base.metadata.create_all)
    yield criar_session_factory(engine)
    await engine.dispose()


@pytest_asyncio.fixture
async def client(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncClient]:
    """Cliente HTTP sobre a aplicacao, com o container apontando para o banco de teste."""
    from main import criar_app

    configuracoes = Configuracoes(
        database_url="sqlite+aiosqlite:///./data/test.sqlite",
        log_nivel="WARNING",
    )
    container = construir_container(configuracoes, session_factory=session_factory)

    app = criar_app(configuracoes)
    app.state.container = container

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://teste") as http:
        yield http
