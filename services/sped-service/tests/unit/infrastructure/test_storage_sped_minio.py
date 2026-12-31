"""Testes unitarios do adapter `MinioStorageSped`.

Cobre:
* Caminho feliz: arquivo encontrado no bucket.
* `NoSuchKey` -> `ArquivoSpedNaoEncontrado` (404).
* `NoSuchBucket` -> `ArquivoSpedNaoEncontrado` (404).
* Outros `S3Error` -> propagados (traduzidos em 502 pelo handler global).
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from minio.error import S3Error

from domain.exceptions.sped import ArquivoSpedNaoEncontrado
from infrastructure.adapters.storage_sped_minio import MinioStorageSped


@pytest.fixture
def cliente_mock() -> MagicMock:
    """Mock do cliente `minio.Minio` com `get_object`."""
    cliente = MagicMock()
    resposta = MagicMock()
    resposta.read.return_value = b"|0000|12345678000195|IE|20260301|20260331|1|SP|"
    resposta.close = MagicMock()
    resposta.release_conn = MagicMock()
    cliente.get_object.return_value = resposta
    return cliente


@pytest.fixture
def adapter(cliente_mock: MagicMock) -> MinioStorageSped:
    """Adapter com cliente MinIO mockado (sem rede).

    Substitui `adapter._cliente` apos construcao: o construtor cria um
    cliente MinIO real (que tentaria conexao de rede em testes), e o
    teste precisa de um mock que apenas registre as chamadas.
    """
    adapter = MinioStorageSped(
        endpoint="localhost:9000",
        access_key="ciap",
        secret_key="ciap-dev-secret",  # noqa: S106 - fixture de teste, sem valor real
        secure=False,
        prefixo_bucket="ciap",
    )
    adapter._cliente = cliente_mock  # injecao direta para teste
    return adapter


@pytest.fixture
def to_thread_sync(monkeypatch: pytest.MonkeyPatch) -> None:
    """Substitui `asyncio.to_thread` por uma versao que executa sincronicamente.

    O adapter importa `asyncio` e chama `asyncio.to_thread(_op)`. Sem
    MinIO rodando, qualquer chamada real de rede demora 2 minutos ate
    timeout. Este fixture substitui `to_thread` no **modulo do adapter**
    para que a funcao passada seja executada no proprio loop.
    """

    async def _fake_to_thread(fn: object, *args: object, **kwargs: object) -> object:
        return fn(*args, **kwargs)

    monkeypatch.setattr(
        "infrastructure.adapters.storage_sped_minio.asyncio.to_thread",
        _fake_to_thread,
    )


async def test_deve_devolver_bytes_quando_objeto_existe(
    adapter: MinioStorageSped,
    cliente_mock: MagicMock,
    to_thread_sync: None,
) -> None:
    """Bucket + chave existentes -> bytes lidos."""
    dados = await adapter.obter("12345678000195", "2026-03/SPED/abc.txt")

    assert dados.startswith(b"|0000|")
    cliente_mock.get_object.assert_called_once_with("ciap-12345678000195", "2026-03/SPED/abc.txt")


async def test_deve_levantar_arquivo_nao_encontrado_quando_no_such_key(
    adapter: MinioStorageSped,
    cliente_mock: MagicMock,
    to_thread_sync: None,
) -> None:
    """`NoSuchKey` do MinIO -> `ArquivoSpedNaoEncontrado` (traduzido em 404)."""
    cliente_mock.get_object.side_effect = S3Error(
        code="NoSuchKey",
        message="objeto nao existe",
        resource="abc.txt",
        request_id="r-1",
        host_id="h-1",
        response=None,  # type: ignore[arg-type]
    )

    with pytest.raises(ArquivoSpedNaoEncontrado) as exc:
        await adapter.obter("12345678000195", "2026-03/SPED/inexistente.txt")
    assert exc.value.cnpj == "12345678000195"
    assert exc.value.chave == "2026-03/SPED/inexistente.txt"


async def test_deve_levantar_arquivo_nao_encontrado_quando_no_such_bucket(
    adapter: MinioStorageSped,
    cliente_mock: MagicMock,
    to_thread_sync: None,
) -> None:
    """`NoSuchBucket` do MinIO -> `ArquivoSpedNaoEncontrado` (404)."""
    cliente_mock.get_object.side_effect = S3Error(
        code="NoSuchBucket",
        message="bucket nao existe",
        resource="ciap-12345678000195",
        request_id="r-1",
        host_id="h-1",
        response=None,  # type: ignore[arg-type]
    )

    with pytest.raises(ArquivoSpedNaoEncontrado):
        await adapter.obter("99999999000199", "2026-03/SPED/abc.txt")


async def test_deve_propagar_outros_s3_errors(
    adapter: MinioStorageSped,
    cliente_mock: MagicMock,
    to_thread_sync: None,
) -> None:
    """Outros erros do MinIO (rede, permissao) sao propagados para o handler global."""
    cliente_mock.get_object.side_effect = S3Error(
        code="AccessDenied",
        message="credenciais invalidas",
        resource="abc.txt",
        request_id="r-1",
        host_id="h-1",
        response=None,  # type: ignore[arg-type]
    )

    with pytest.raises(S3Error):
        await adapter.obter("12345678000195", "2026-03/SPED/abc.txt")
