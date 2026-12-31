"""Fixtures compartilhadas dos testes do sped-service."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from core.config import Configuracoes
from core.container import construir_container
from infrastructure.adapters.sqlite_armazenamento_sped import SqliteArmazenamentoSped
from infrastructure.persistence.cache_lru_engines import (
    CacheLruEnginesSped,
    ParametrosCacheSped,
)
from infrastructure.persistence.repositories.sqlalchemy_registros_sped_repository import (
    SqlAlchemyRegistrosSpedRepository,
)
from tests.factories.cnpj_factory import cnpj_de_indice
from tests.unit.application.fakes import BuscadorBytesArquivoFake, RelogioFixo

# CNPJ com DV valido (indice 1 -> 12345678000195). Todos os testes que
# precisam de um CNPJ **valido** (validado pelo dominio, como o endpoint
# HTTP) usam este. Testes de unidade/integracao do repositorio (que NAO
# passam pelo CNPJ VO) podem usar qualquer string.
CNPJ_TESTE = cnpj_de_indice(1)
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


# ---------- fixtures para testes de integracao HTTP ----------


@pytest.fixture
def configuracoes_teste(tmp_path: Path) -> Configuracoes:
    """Configuracoes com diretorio temporario de dados por CNPJ."""
    return Configuracoes(
        diretorio_dados_sped=str(tmp_path / "sped"),
        cache_engines_maximo=4,
        log_nivel="WARNING",
    )


@pytest.fixture
def buscador_fake() -> BuscadorBytesArquivoFake:
    """Buscador em memoria (sem MinIO)."""
    return BuscadorBytesArquivoFake()


@pytest_asyncio.fixture
async def client(
    configuracoes_teste: Configuracoes,
    buscador_fake: BuscadorBytesArquivoFake,
) -> AsyncIterator[AsyncClient]:
    """Cliente HTTP sobre a aplicacao, com container apontando para o fake e SQLite temporario.

    O container e construido manualmente para injetar o `buscador_fake`
    em vez do adapter MinIO - assim o teste de integracao nao depende
    de MinIO rodando.
    """
    from main import criar_app

    container = construir_container(configuracoes_teste, buscador=buscador_fake)

    app = criar_app(configuracoes_teste)
    app.state.container = container

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://teste") as http:
        yield http
