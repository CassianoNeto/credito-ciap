"""Testes do domain service de geracao das 48 parcelas (rateio 1/48)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from domain.services.calcular_parcelas import CalcularParcelasCiap
from domain.value_objects.competencia import Competencia


def _calcular(valor_base: str, dia: int = 15, ano: int = 2026, mes: int = 3):
    return CalcularParcelasCiap().calcular(Decimal(valor_base), date(ano, mes, dia))


def test_deve_fechar_a_soma_das_48_parcelas_no_valor_base_exato():
    parcelas = _calcular("3240.00")

    assert len(parcelas) == 48
    assert sum((p.valor for p in parcelas), start=Decimal("0.00")) == Decimal("3240.00")


def test_deve_ajustar_a_48a_parcela_com_o_residuo_de_centavos():
    parcelas = _calcular("100.01")

    soma_ate_a_47 = sum((p.valor for p in parcelas[:47]), start=Decimal("0.00"))
    assert parcelas[47].valor == Decimal("100.01") - soma_ate_a_47
    assert parcelas[47].valor != parcelas[46].valor


def test_deve_gerar_48_parcelas_zeradas_para_bem_integralizado():
    parcelas = _calcular("0.00")

    assert len(parcelas) == 48
    assert all(p.valor == Decimal("0.00") for p in parcelas)


def test_deve_vencer_a_primeira_parcela_na_competencia_da_aquisicao():
    parcelas = _calcular("1000.00")

    assert parcelas[0].numero == 1
    assert parcelas[0].competencia == Competencia(2026, 3)


def test_deve_vencer_a_48a_parcela_47_meses_depois_da_aquisicao():
    parcelas = _calcular("1000.00")

    assert parcelas[47].numero == 48
    assert parcelas[47].competencia == Competencia(2030, 2)


def test_deve_numerar_as_parcelas_de_1_a_48_em_ordem():
    parcelas = _calcular("500.00")

    assert [p.numero for p in parcelas] == list(range(1, 49))


def test_deve_vencer_uma_parcela_por_competencia():
    parcelas = _calcular("500.00")

    competencias = [p.competencia for p in parcelas]
    assert len(set(competencias)) == 48
