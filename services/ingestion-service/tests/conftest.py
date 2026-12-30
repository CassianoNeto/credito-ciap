"""Fixtures compartilhadas dos testes do ingestion-service."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from core.config import Configuracoes
from core.container import Container, construir_container
from infrastructure.persistence.models.arquivo_model import Base
from infrastructure.persistence.session import criar_engine, criar_session_factory


@pytest.fixture
def data_referencia():
    """Data de referencia fixa para manter determinismo."""
    from datetime import UTC, datetime

    return datetime(2026, 12, 30, tzinfo=UTC)


@pytest_asyncio.fixture
async def session_factory(tmp_path: Path):
    """Fabrica de sessoes sobre um banco SQLite temporario.

    Cria todas as tabelas (arquivos, lotes_xml, lote_xml_itens) via
    `Base.metadata.create_all`, que respeita a ordem das FKs.
    """
    engine = criar_engine(f"sqlite+aiosqlite:///{tmp_path}/test_ingestion.sqlite")
    async with engine.begin() as conexao:
        await conexao.run_sync(Base.metadata.create_all)
    yield criar_session_factory(engine)
    await engine.dispose()


@pytest_asyncio.fixture
async def container_com_fakes(session_factory) -> AsyncIterator[Container]:
    """Container com adapters reais de DB e stubs em memoria para I/O externo.

    Substitui os adapters de MinIO, Redis e HTTP-Empresas por fakes
    deterministicos. Ideal para testes de integracao HTTP.
    """

    class FakeRedis:
        async def xadd(self, stream, fields):
            return "1-0"

        async def aclose(self) -> None:
            pass

    class FakeHttpEmpresas:
        def __init__(self, existe: bool = True) -> None:
            self._existe = existe

        async def empresa_existe(self, cnpj: str) -> bool:
            return self._existe

        async def fechar(self) -> None:
            pass

    class FakeArmazenamento:
        def __init__(self) -> None:
            self.objetos: dict[str, bytes] = {}

        async def guardar(self, **kwargs) -> str:
            chave = (
                f"{kwargs['competencia']}/{kwargs['tipo']}/{kwargs['sha256']}.{kwargs['extensao']}"
            )
            self.objetos[chave] = kwargs["conteudo"]
            return chave

        async def guardar_de_buffer(self, **kwargs) -> str:
            buffer = kwargs["buffer"]
            buffer.seek(0)
            return await self.guardar(
                cnpj=kwargs["cnpj"],
                competencia=kwargs["competencia"],
                tipo=kwargs["tipo"],
                extensao=kwargs["extensao"],
                sha256=kwargs["sha256"],
                conteudo=buffer.read(),
            )

        async def existe(self, *, cnpj: str, chave: str) -> bool:
            return chave in self.objetos

    class FakeFila:
        def __init__(self) -> None:
            self.jobs: list = []

        async def publicar(self, job) -> str:
            self.jobs.append(job)
            return f"msg-{len(self.jobs)}"

    config = Configuracoes(
        database_url="sqlite+aiosqlite:///:memory:",
        log_nivel="WARNING",
    )
    container = construir_container(
        config, session_factory=session_factory, redis_client=FakeRedis()
    )
    container.registrar_arquivo._armazenamento = FakeArmazenamento()  # type: ignore[attr-defined]
    container.registrar_arquivo._fila = FakeFila()  # type: ignore[attr-defined]
    container.registrar_arquivo._validador_empresa = FakeHttpEmpresas(existe=True)  # type: ignore[attr-defined]
    yield container
    await container.encerrar()


@pytest_asyncio.fixture
async def client(container_com_fakes: Container) -> AsyncIterator[AsyncClient]:
    """Cliente HTTP sobre a aplicacao, com o container apontando para o banco de teste."""
    from main import criar_app

    config = Configuracoes(database_url="sqlite+aiosqlite:///:memory:", log_nivel="WARNING")
    app = criar_app(configuracoes=config)
    app.state.container = container_com_fakes
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://teste") as http:
        yield http
