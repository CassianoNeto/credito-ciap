"""Fixtures compartilhadas dos testes do credit-service."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
import pytest_asyncio

from application.use_cases.apurar_ciap import ApurarCiapUseCase
from core.config import Configuracoes
from core.container import Container
from infrastructure.persistence.armazenamento_credito import ArmazenamentoCredito
from infrastructure.persistence.repositories.sqlalchemy_apuracao_ciap_repository import (
    SqlAlchemyApuracaoCiapRepository,
)
from infrastructure.persistence.repositories.sqlalchemy_parametros_tributarios_repository import (
    SqlAlchemyParametrosTributariosRepository,
)
from tests.unit.application.fakes import FonteMovimentacoesSpedFake

CNPJ_TESTE = "12345678000195"
COMPETENCIA_TESTE = "2026-03"


@pytest.fixture
def configuracoes_teste(tmp_path: Path) -> Configuracoes:
    """Configuracoes apontando para diretorio temporario."""
    return Configuracoes(
        diretorio_dados_credito=str(tmp_path / "credito"),
        caminho_catalogo_parametros=str(tmp_path / "credito" / "parametros.sqlite"),
        log_nivel="WARNING",
    )


@pytest.fixture
def fonte_sped() -> FonteMovimentacoesSpedFake:
    """Fonte do Bloco G em memoria (sem sped-service rodando)."""
    return FonteMovimentacoesSpedFake()


@pytest.fixture
def armazenamento(configuracoes_teste: Configuracoes) -> ArmazenamentoCredito:
    """Armazenamento SQLite por CNPJ em diretorio temporario."""
    return ArmazenamentoCredito(
        diretorio_base=configuracoes_teste.diretorio_dados_credito,
        capacidade=4,
    )


@pytest.fixture
def repositorio_apuracao(
    armazenamento: ArmazenamentoCredito,
) -> SqlAlchemyApuracaoCiapRepository:
    """Repository real de apuracoes (SQLite por CNPJ)."""
    return SqlAlchemyApuracaoCiapRepository(armazenamento)


@pytest.fixture
def repositorio_parametros(
    configuracoes_teste: Configuracoes,
) -> SqlAlchemyParametrosTributariosRepository:
    """Catalogo real de parametros tributarios."""
    return SqlAlchemyParametrosTributariosRepository(
        configuracoes_teste.caminho_catalogo_parametros
    )


@pytest_asyncio.fixture
async def container(
    armazenamento: ArmazenamentoCredito,
    repositorio_apuracao: SqlAlchemyApuracaoCiapRepository,
    repositorio_parametros: SqlAlchemyParametrosTributariosRepository,
    fonte_sped: FonteMovimentacoesSpedFake,
) -> AsyncIterator[Container]:
    """Container com a fonte do Bloco G em memoria."""
    await repositorio_parametros.inicializar()
    yield Container(
        armazenamento=armazenamento,
        repositorio_apuracao=repositorio_apuracao,
        repositorio_parametros=repositorio_parametros,
        apurar_ciap=ApurarCiapUseCase(
            fonte_sped=fonte_sped,
            parametros=repositorio_parametros,
            repositorio=repositorio_apuracao,
        ),
        cliente_http=httpx.AsyncClient(),
    )
    await armazenamento.limpar()
    await repositorio_parametros.encerrar()


@pytest_asyncio.fixture
async def client(container: Container) -> AsyncIterator[httpx.AsyncClient]:
    """Cliente HTTP sobre a aplicacao, com o container de teste."""
    from main import criar_app

    app = criar_app()
    app.state.container = container
    transporte = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transporte, base_url="http://teste") as cliente:
        yield cliente
