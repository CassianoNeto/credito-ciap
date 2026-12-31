"""Testes do domain service de rateio (ano de rateio, parcela, saldo remanescente)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from domain.services.calcular_parcelas import CalcularParcelasCiap
from domain.services.calcular_rateio import CalcularRateio
from domain.value_objects.competencia import Competencia


def test_deve_calcular_o_ano_de_rateio_pelos_meses_decorridos():
    rateio = CalcularRateio()

    assert rateio.ano_rateio(1) == 1
    assert rateio.ano_rateio(12) == 1
    assert rateio.ano_rateio(13) == 2
    assert rateio.ano_rateio(24) == 2
    assert rateio.ano_rateio(25) == 3
    assert rateio.ano_rateio(48) == 4


def test_deve_calcular_o_numero_global_da_parcela_de_1_a_48():
    rateio = CalcularRateio()

    assert rateio.numero_parcela(1) == 1
    assert rateio.numero_parcela(12) == 12
    assert rateio.numero_parcela(13) == 13
    assert rateio.numero_parcela(24) == 24
    assert rateio.numero_parcela(25) == 25
    assert rateio.numero_parcela(48) == 48


def test_deve_calcular_os_meses_decorridos_desde_a_aquisicao():
    rateio = CalcularRateio()

    assert rateio.meses_decorridos(date(2026, 3, 15), Competencia(2026, 3)) == 1
    assert rateio.meses_decorridos(date(2026, 3, 15), Competencia(2026, 4)) == 2
    assert rateio.meses_decorridos(date(2026, 3, 15), Competencia(2027, 3)) == 13


def test_deve_calcular_os_meses_restantes_do_rateio():
    rateio = CalcularRateio()

    assert rateio.meses_restantes(1) == 47
    assert rateio.meses_restantes(48) == 0
    assert rateio.meses_restantes(60) == 0


def test_deve_descontar_do_saldo_remanescente_as_parcelas_ja_apropriadas():
    rateio = CalcularRateio()
    parcelas = CalcularParcelasCiap().calcular(Decimal("4800.00"), date(2026, 3, 15))

    saldo = rateio.saldo_remanescente(
        credito_base=Decimal("4800.00"),
        parcelas=parcelas,
        competencia=Competencia(2026, 6),
    )

    # Parcelas vencidas em 2026-03, 2026-04 e 2026-05 ja foram apropriadas.
    assert saldo == Decimal("4800.00") - Decimal("300.00")


def test_deve_manter_em_aberto_a_parcela_que_vence_na_competencia_da_baixa():
    rateio = CalcularRateio()
    parcelas = CalcularParcelasCiap().calcular(Decimal("4800.00"), date(2026, 3, 15))

    saldo = rateio.saldo_remanescente(
        credito_base=Decimal("4800.00"),
        parcelas=parcelas,
        competencia=Competencia(2026, 4),
    )

    assert saldo == Decimal("4700.00")
