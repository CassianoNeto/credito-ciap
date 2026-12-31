"""Testes do domain service de estorno na baixa."""

from __future__ import annotations

from decimal import Decimal

from domain.services.calcular_estorno import CalcularEstornoBaixa
from domain.value_objects.indice_participacao import IndiceParticipacao


def _indice(valor: str) -> IndiceParticipacao:
    return IndiceParticipacao(valor=Decimal(valor))


def test_deve_estornar_proporcionalmente_ao_indice_de_participacao():
    estorno = CalcularEstornoBaixa().calcular(
        saldo_remanescente=Decimal("1000.00"),
        indice=_indice("0.700000"),
        meses_restantes=24,
        estorno_total=False,
    )

    # 1000.00 x 0.7 x (24/48)
    assert estorno == Decimal("350.00")


def test_deve_estornar_o_saldo_total_quando_o_indice_e_zero():
    estorno = CalcularEstornoBaixa().calcular(
        saldo_remanescente=Decimal("1000.00"),
        indice=_indice("0.000000"),
        meses_restantes=24,
        estorno_total=False,
    )

    assert estorno == Decimal("1000.00")


def test_deve_estornar_o_saldo_total_na_saida_por_perecimento():
    estorno = CalcularEstornoBaixa().calcular(
        saldo_remanescente=Decimal("1000.00"),
        indice=_indice("1.000000"),
        meses_restantes=24,
        estorno_total=True,
    )

    assert estorno == Decimal("1000.00")


def test_deve_devolver_estorno_zero_quando_nao_ha_saldo_remanescente():
    estorno = CalcularEstornoBaixa().calcular(
        saldo_remanescente=Decimal("0.00"),
        indice=_indice("0.700000"),
        meses_restantes=24,
        estorno_total=False,
    )

    assert estorno == Decimal("0.00")


def test_deve_devolver_estorno_zero_quando_o_rateio_ja_foi_cumprido():
    estorno = CalcularEstornoBaixa().calcular(
        saldo_remanescente=Decimal("1000.00"),
        indice=_indice("0.700000"),
        meses_restantes=0,
        estorno_total=False,
    )

    assert estorno == Decimal("0.00")
