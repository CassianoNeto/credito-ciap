"""Testes da entidade Arquivo e suas transicoes de status."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from contracts.ingestao.arquivo import StatusArquivo, TipoArquivo

from domain.entities.arquivo import Arquivo
from domain.exceptions.ingestao import TransicaoDeStatusInvalida
from domain.value_objects.cnpj import CNPJ
from domain.value_objects.competencia import Competencia


def _agora() -> datetime:
    return datetime.now(UTC)


def _arquivo(status: StatusArquivo = StatusArquivo.RECEBIDO) -> Arquivo:
    return Arquivo(
        id="x",
        cnpj=CNPJ("12.345.678/0001-95"),
        tipo=TipoArquivo.SPED_FISCAL,
        competencia=Competencia.de_string("2026-12"),
        nome_original="sped.txt",
        storage_key="12345678000195/2026-12/SPED_FISCAL/abc.txt",
        sha256="a" * 64,
        tamanho_bytes=100,
        status=status,
    )


def test_deve_avancar_de_recebido_para_validado() -> None:
    arq = _arquivo()
    novo = arq.com_status(StatusArquivo.VALIDADO, atualizado_em=_agora())
    assert novo.status == StatusArquivo.VALIDADO


def test_deve_rejeitar_transicao_invalida() -> None:
    arq = _arquivo(StatusArquivo.RECEBIDO)
    with pytest.raises(TransicaoDeStatusInvalida) as exc_info:
        arq.com_status(StatusArquivo.PROCESSADO, atualizado_em=_agora())
    assert exc_info.value.codigo == "TRANSICAO_DE_STATUS_INVALIDA"


def test_deve_permitir_reenvio_a_partir_de_erro() -> None:
    arq = _arquivo(StatusArquivo.ERRO)
    novo = arq.com_status(StatusArquivo.RECEBIDO, atualizado_em=_agora())
    assert novo.status == StatusArquivo.RECEBIDO


def test_deve_rejeitar_nome_vazio() -> None:
    with pytest.raises(ValueError):
        Arquivo(
            id="x",
            cnpj=CNPJ("12.345.678/0001-95"),
            tipo=TipoArquivo.SPED_FISCAL,
            competencia=Competencia.de_string("2026-12"),
            nome_original="",
            storage_key="k",
            sha256="a" * 64,
            tamanho_bytes=100,
            status=StatusArquivo.RECEBIDO,
        )


def test_deve_rejeitar_sha256_invalido() -> None:
    with pytest.raises(ValueError):
        Arquivo(
            id="x",
            cnpj=CNPJ("12.345.678/0001-95"),
            tipo=TipoArquivo.SPED_FISCAL,
            competencia=Competencia.de_string("2026-12"),
            nome_original="x.txt",
            storage_key="k",
            sha256="curto",
            tamanho_bytes=100,
            status=StatusArquivo.RECEBIDO,
        )
