"""Testes da maquina de estados do processamento."""

from __future__ import annotations

import pytest
from contracts.eventos.processamento import EtapaProcessamento

from domain.exceptions.processamento import TransicaoDeStatusInvalida
from domain.services.maquina_estados import (
    etapas_do_ciclo,
    exigir_transicao,
    pode_transicionar,
)


def test_deve_permitir_o_ciclo_completo() -> None:
    assert pode_transicionar(EtapaProcessamento.NA_FILA, EtapaProcessamento.LENDO_SPED)
    assert pode_transicionar(EtapaProcessamento.LENDO_SPED, EtapaProcessamento.PARSEANDO_SPED)
    assert pode_transicionar(EtapaProcessamento.CRUZANDO_XML, EtapaProcessamento.CALCULANDO_CIAP)
    assert pode_transicionar(EtapaProcessamento.CALCULANDO_CIAP, EtapaProcessamento.CONCLUIDA)


def test_deve_recusar_transicao_de_etapa_final() -> None:
    with pytest.raises(TransicaoDeStatusInvalida):
        exigir_transicao(EtapaProcessamento.CONCLUIDA, EtapaProcessamento.LENDO_SPED)


def test_deve_recusar_transicao_que_pula_etapa() -> None:
    with pytest.raises(TransicaoDeStatusInvalida):
        exigir_transicao(EtapaProcessamento.NA_FILA, EtapaProcessamento.CALCULANDO_CIAP)


def test_deve_incluir_o_cruzamento_quando_ha_xml_de_entrada() -> None:
    etapas = etapas_do_ciclo(("SPED_FISCAL", "XML_ENTRADA"))

    assert EtapaProcessamento.CRUZANDO_XML in etapas
    assert EtapaProcessamento.CALCULANDO_CIAP in etapas


def test_deve_dispensar_o_cruzamento_quando_nao_ha_xml_de_entrada() -> None:
    etapas = etapas_do_ciclo(("SPED_FISCAL",))

    assert EtapaProcessamento.CRUZANDO_XML not in etapas
    assert EtapaProcessamento.LENDO_XML not in etapas
    assert EtapaProcessamento.CALCULANDO_CIAP in etapas
