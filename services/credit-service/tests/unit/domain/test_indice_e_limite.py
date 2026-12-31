"""Testes do indice de participacao, da perda por nao tributacao e do limite."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from contracts.common.tipos import RegimeTributario

from domain.exceptions.credito import IndiceParticipacaoInvalido
from domain.services.calcular_perda import CalcularPerdaParticipacao
from domain.services.verificar_limite import VerificarLimiteApropriacao
from domain.value_objects.indice_participacao import IndiceParticipacao
from domain.value_objects.limite_apropriacao import LimiteApropriacao


def test_deve_calcular_o_indice_como_icms_sobre_valor_total():
    indice = IndiceParticipacao.calcular(Decimal("1800.00"), Decimal("10000.00"))

    assert indice.valor == Decimal("0.180000")


def test_deve_rejeitar_valor_total_zero_sem_assumir_indice_zero():
    try:
        IndiceParticipacao.calcular(Decimal("0.00"), Decimal("0.00"))
    except IndiceParticipacaoInvalido as erro:
        assert erro.codigo == "INDICE_PARTICIPACAO_INVALIDO"
    else:
        raise AssertionError("deveria rejeitar valor total zero")


def test_deve_rejeitar_indice_fora_da_faixa_zero_a_um():
    try:
        IndiceParticipacao(valor=Decimal("1.5"))
    except IndiceParticipacaoInvalido as erro:
        assert erro.codigo == "INDICE_PARTICIPACAO_INVALIDO"
    else:
        raise AssertionError("deveria rejeitar indice acima de 1")


def test_deve_calcular_a_perda_por_nao_tributacao():
    perda = CalcularPerdaParticipacao().calcular(
        credito_base=Decimal("1800.00"),
        indice=IndiceParticipacao(valor=Decimal("0.700000")),
    )

    assert perda == Decimal("540.00")


def test_deve_nao_haver_perda_com_indice_total():
    perda = CalcularPerdaParticipacao().calcular(
        credito_base=Decimal("1800.00"),
        indice=IndiceParticipacao(valor=Decimal("1.000000")),
    )

    assert perda == Decimal("0.00")


def _limite(valor: str) -> LimiteApropriacao:
    return LimiteApropriacao(
        uf="SP",
        regime=RegimeTributario.PRESUMIDO,
        valor=Decimal(valor),
        vigencia_inicio=date(2020, 1, 1),
        vigencia_fim=None,
        meses_apropriacao=48,
        fundamento_legal="art. 26, §3º, III, Lei 9.249/1995",
    )


def test_deve_sinalizar_excedeu_limite_no_regime_presumido():
    excedeu, avisos = VerificarLimiteApropriacao().verificar(
        saldo_final=Decimal("5000.00"),
        regime=RegimeTributario.PRESUMIDO,
        limite=_limite("3000.00"),
    )

    assert excedeu is True
    assert len(avisos) == 1
    assert "ultrapassa o limite" in avisos[0]


def test_deve_nao_sinalizar_excedeu_limite_no_regime_real():
    excedeu, avisos = VerificarLimiteApropriacao().verificar(
        saldo_final=Decimal("5000.00"),
        regime=RegimeTributario.REAL,
        limite=None,
    )

    assert excedeu is False
    assert avisos == ()


def test_deve_nao_sinalizar_excedeu_limite_quando_o_saldo_cabe_no_limite():
    excedeu, avisos = VerificarLimiteApropriacao().verificar(
        saldo_final=Decimal("2000.00"),
        regime=RegimeTributario.PRESUMIDO,
        limite=_limite("3000.00"),
    )

    assert excedeu is False
    assert avisos == ()
