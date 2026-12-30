"""Fixtures compartilhadas dos testes do sped-service."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
import pytest_asyncio

from infrastructure.adapters.sqlite_armazenamento_sped import SqliteArmazenamentoSped
from infrastructure.persistence.cache_lru_engines import (
    CacheLruEnginesSped,
    ParametrosCacheSped,
)
from infrastructure.persistence.repositories.sqlalchemy_registros_sped_repository import (
    SqlAlchemyRegistrosSpedRepository,
)
from tests.unit.application.fakes import RelogioFixo

CNPJ_TESTE = "12345678000199"
COMPETENCIA_TESTE = "2026-03"


@pytest.fixture
def data_referencia() -> datetime:
    """Data de referencia fixa para manter determinismo."""
    return datetime(2026, 12, 30, tzinfo=UTC)


@pytest_asyncio.fixture
async def cache_sped(tmp_path: Path) -> AsyncIterator[CacheLruEnginesSped]:
    """Cache LRU de engines apontando para um diretorio temporario."""
    cache = CacheLruEnginesSped(ParametrosCacheSped(diretorio_base=tmp_path / "sped", capacidade=4))
    yield cache
    await cache.limpar()


@pytest_asyncio.fixture
async def armazenamento_sped(
    cache_sped: CacheLruEnginesSped,
) -> AsyncIterator[SqliteArmazenamentoSped]:
    """Adapter de armazenamento apontando para o cache temporario."""
    yield SqliteArmazenamentoSped(cache_sped)


@pytest_asyncio.fixture
async def repositorio_sped(
    armazenamento_sped: SqliteArmazenamentoSped,
) -> AsyncIterator[SqlAlchemyRegistrosSpedRepository]:
    """Repositorio real (SQLite) com relogio deterministico."""
    yield SqlAlchemyRegistrosSpedRepository(armazenamento_sped, RelogioFixo())
