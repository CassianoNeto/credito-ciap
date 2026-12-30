"""Testes do cache LRU de engines SQLite por CNPJ."""

from __future__ import annotations

from pathlib import Path

import pytest

from infrastructure.persistence.cache_lru_engines import (
    CacheLruEnginesSped,
    ParametrosCacheSped,
)

CNPJ_A = "11111111000111"
CNPJ_B = "22222222000122"
CNPJ_C = "33333333000133"


def _cache(tmp_path: Path, capacidade: int = 2) -> CacheLruEnginesSped:
    return CacheLruEnginesSped(
        ParametrosCacheSped(diretorio_base=tmp_path / "sped", capacidade=capacidade)
    )


def test_deve_resolver_caminho_do_arquivo_por_cnpj(tmp_path: Path) -> None:
    """O caminho deve seguir o padrao `sped-{cnpj}.sqlite`."""
    cache = _cache(tmp_path)

    caminho = cache.caminho_arquivo(CNPJ_A)

    assert caminho.name == f"sped-{CNPJ_A}.sqlite"
    assert caminho.parent == tmp_path / "sped"


@pytest.mark.asyncio
async def test_deve_criar_engine_na_primeira_requisicao(tmp_path: Path) -> None:
    """O primeiro `obter` cria o engine e o diretorio do arquivo."""
    cache = _cache(tmp_path)

    engine = await cache.obter(CNPJ_A)

    assert engine is not None
    assert cache.tamanho() == 1
    assert cache.caminho_arquivo(CNPJ_A).parent.is_dir()


@pytest.mark.asyncio
async def test_deve_reutilizar_engine_em_requisicoes_seguintes(tmp_path: Path) -> None:
    """O segundo `obter` do mesmo CNPJ deve devolver o mesmo engine."""
    cache = _cache(tmp_path)

    primeiro = await cache.obter(CNPJ_A)
    segundo = await cache.obter(CNPJ_A)

    assert primeiro is segundo
    assert cache.tamanho() == 1


@pytest.mark.asyncio
async def test_deve_descartar_engine_menos_recente_ao_exceder_capacidade(
    tmp_path: Path,
) -> None:
    """Ao exceder a capacidade, o engine menos recentemente usado e descartado."""
    cache = _cache(tmp_path, capacidade=2)

    await cache.obter(CNPJ_A)
    await cache.obter(CNPJ_B)
    await cache.obter(CNPJ_C)  # excede a capacidade -> descarta A

    assert cache.tamanho() == 2
    assert not cache._cache.get(CNPJ_A)


@pytest.mark.asyncio
async def test_deve_considerar_acesso_como_uso_no_lru(tmp_path: Path) -> None:
    """Reusar um engine deve protege-lo do descarte (movimento para o fim)."""
    cache = _cache(tmp_path, capacidade=2)

    await cache.obter(CNPJ_A)
    await cache.obter(CNPJ_B)
    await cache.obter(CNPJ_A)  # A volta para o final do LRU
    await cache.obter(CNPJ_C)  # descarta B (o menos recente), nao A

    assert cache._cache.get(CNPJ_A) is not None
    assert cache._cache.get(CNPJ_B) is None
    assert cache.tamanho() == 2


@pytest.mark.asyncio
async def test_deve_descartar_engine_especifico(tmp_path: Path) -> None:
    """`descartar(cnpj)` fecha e remove apenas o engine indicado."""
    cache = _cache(tmp_path, capacidade=3)

    await cache.obter(CNPJ_A)
    await cache.obter(CNPJ_B)

    removido = await cache.descartar(CNPJ_A)

    assert removido is True
    assert cache.tamanho() == 1
    assert await cache.descartar(CNPJ_A) is False


@pytest.mark.asyncio
async def test_deve_fechar_todos_os_engines_no_limpar(tmp_path: Path) -> None:
    """`limpar` fecha todos os engines e esvazia o cache."""
    cache = _cache(tmp_path, capacidade=3)

    await cache.obter(CNPJ_A)
    await cache.obter(CNPJ_B)

    await cache.limpar()

    assert cache.tamanho() == 0
