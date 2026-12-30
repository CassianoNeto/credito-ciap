"""Testes do stream hash (SHA-256 em streaming)."""

from __future__ import annotations

import hashlib

import pytest

from domain.exceptions.ingestao import ArquivoMuitoGrande
from domain.services.stream_hash import consumir


async def _gerar(blocos):
    for b in blocos:
        yield b


async def test_deve_calcular_sha256_em_streaming() -> None:
    dado = b"ola mundo streaming"
    esperado = hashlib.sha256(dado).hexdigest()
    resultado = await consumir(_gerar([dado]), limite_bytes=1024)
    assert resultado.sha256 == esperado
    assert resultado.tamanho_bytes == len(dado)
    assert resultado.buffer.read() == dado
    resultado.buffer.close()


async def test_deve_consumir_em_multiplos_chunks() -> None:
    dado = b"x" * 100
    chunks = [dado[i : i + 10] for i in range(0, len(dado), 10)]
    resultado = await consumir(_gerar(chunks), limite_bytes=1024)
    assert resultado.tamanho_bytes == 100
    assert len(resultado.sha256) == 64
    assert resultado.buffer.read() == dado
    resultado.buffer.close()


async def test_deve_rejeitar_stream_maior_que_limite() -> None:
    with pytest.raises(ArquivoMuitoGrande) as exc_info:
        await consumir(_gerar([b"x" * 2000]), limite_bytes=1000)
    assert exc_info.value.codigo == "ARQUIVO_MUITO_GRANDE"
    assert exc_info.value.tamanho_bytes == 2000
    assert exc_info.value.limite_bytes == 1000


async def test_deve_rejeitar_stream_vazio() -> None:
    with pytest.raises(ArquivoMuitoGrande) as exc_info:
        await consumir(_gerar([]), limite_bytes=1000)
    assert exc_info.value.tamanho_bytes == 0
