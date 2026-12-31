"""Testes do caso de uso de apuracao do CIAP 1/48."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from contracts.common.tipos import RegimeTributario

from application.dto.apuracao_dto import ApurarCiapComando
from application.ports.credito import BemSped, SaldoSpedG110
from application.use_cases.apurar_ciap import ApurarCiapUseCase
from domain.entities.movimentacao_bem import MovimentacaoBem
from domain.exceptions.credito import ParametroTributarioNaoEncontrado
from domain.value_objects.competencia import Competencia
from domain.value_objects.limite_apropriacao import LimiteApropriacao
from domain.value_objects.tipo_movimentacao import TipoMovimentacaoCiap
from tests.factories.cnpj_factory import cnpj_de_indice
from tests.unit.application.fakes import (
    FonteMovimentacoesSpedFake,
    RepositorioApuracaoCiapFake,
    RepositorioParametrosTributariosFake,
)

CNPJ = cnpj_de_indice(1)
COMPETENCIA = Competencia(2026, 3)


def _movimento(
    cod_ind_bem: str, tipo: TipoMovimentacaoCiap, data: date, valor_icms: str
) -> MovimentacaoBem:
    return MovimentacaoBem(
        cod_ind_bem=cod_ind_bem,
        tipo=tipo,
        data=data,
        competencia=Competencia.de_data(data),
        valor_icms=Decimal(valor_icms),
    )


def _caso_de_uso(
    fonte: FonteMovimentacoesSpedFake,
    parametros: RepositorioParametrosTributariosFake | None = None,
    repositorio: RepositorioApuracaoCiapFake | None = None,
) -> ApurarCiapUseCase:
    return ApurarCiapUseCase(
        fonte_sped=fonte,
        parametros=parametros or RepositorioParametrosTributariosFake(),
        repositorio=repositorio or RepositorioApuracaoCiapFake(),
    )


def _comando(regime: RegimeTributario = RegimeTributario.REAL) -> ApurarCiapComando:
    return ApurarCiapComando(
        cnpj=CNPJ,
        competencia=COMPETENCIA,
        uf="SP",
        regime=regime,
    )


async def test_deve_apurar_a_entrada_e_a_perda_de_um_bem_adquirido():
    fonte = FonteMovimentacoesSpedFake()
    fonte.cadastrar_bem(BemSped(cod_ind_bem="BEM-01", valor_total=Decimal("10000.00")))
    fonte.cadastrar_movimento(
        _movimento("BEM-01", TipoMovimentacaoCiap.IM, date(2026, 3, 15), "1800.00")
    )

    resultado = await _caso_de_uso(fonte).execute(_comando())

    # Indice = 1800/10000 = 0.18; credito base = 1800 x 0.18 = 324.00
    assert resultado.saldo.entradas == Decimal("324.00")
    # Perda = 324.00 x (1 - 0.18) = 265.68
    assert resultado.saldo.perdas == Decimal("265.68")
    assert resultado.saldo.estornos == Decimal("0.00")
    assert resultado.saldo.saldo_final == Decimal("58.32")


async def test_deve_apropriar_a_primeira_parcela_na_competencia_da_aquisicao():
    fonte = FonteMovimentacoesSpedFake()
    fonte.cadastrar_bem(BemSped(cod_ind_bem="BEM-01", valor_total=Decimal("10000.00")))
    fonte.cadastrar_movimento(
        _movimento("BEM-01", TipoMovimentacaoCiap.IM, date(2026, 3, 15), "1800.00")
    )

    resultado = await _caso_de_uso(fonte).execute(_comando())

    assert len(resultado.parcelas) == 1
    assert resultado.parcelas[0].numero == 1
    assert resultado.parcelas[0].valor == Decimal("6.75")
    assert resultado.parcelas[0].codigo == "BEM-01"
    assert resultado.saldo.total_parcelas == 1


async def test_deve_estornar_proporcionalmente_na_baixa_do_bem():
    fonte = FonteMovimentacoesSpedFake()
    fonte.cadastrar_bem(BemSped(cod_ind_bem="BEM-02", valor_total=Decimal("10000.00")))
    fonte.cadastrar_movimento(
        _movimento("BEM-02", TipoMovimentacaoCiap.IM, date(2026, 1, 10), "1000.00")
    )
    fonte.cadastrar_movimento(
        _movimento("BEM-02", TipoMovimentacaoCiap.BA, date(2026, 3, 20), "0.00")
    )

    resultado = await _caso_de_uso(fonte).execute(_comando())

    # Indice = 1000/10000 = 0.10; credito base = 100.00
    # Saldo remanescente em 2026-03 = 100.00 - 2 parcelas de 2.08 = 95.84
    # Estorno = 95.84 x 0.10 x (45/48) = 8.985 -> 8.99
    assert resultado.saldo.entradas == Decimal("100.00")
    assert resultado.saldo.estornos == Decimal("8.99")
    assert any("Estorno do bem BEM-02" in aviso for aviso in resultado.avisos)


async def test_deve_rejeitar_parametro_ausente_sem_zero_silencioso():
    fonte = FonteMovimentacoesSpedFake()
    parametros = RepositorioParametrosTributariosFake(limite=None)

    with pytest.raises(ParametroTributarioNaoEncontrado) as erro:
        await _caso_de_uso(fonte, parametros).execute(_comando(RegimeTributario.PRESUMIDO))

    assert erro.value.codigo == "PARAMETRO_TRIBUTARIO_NAO_ENCONTRADO"


async def test_deve_sinalizar_excedeu_limite_no_regime_presumido():
    fonte = FonteMovimentacoesSpedFake()
    fonte.cadastrar_bem(BemSped(cod_ind_bem="BEM-01", valor_total=Decimal("10000.00")))
    fonte.cadastrar_movimento(
        _movimento("BEM-01", TipoMovimentacaoCiap.IM, date(2026, 3, 15), "1800.00")
    )
    parametros = RepositorioParametrosTributariosFake(
        limite=LimiteApropriacao(
            uf="SP",
            regime=RegimeTributario.PRESUMIDO,
            valor=Decimal("10.00"),
            vigencia_inicio=date(2020, 1, 1),
            vigencia_fim=None,
            meses_apropriacao=48,
            fundamento_legal="art. 26, §3º, III, Lei 9.249/1995",
        )
    )

    resultado = await _caso_de_uso(fonte, parametros).execute(_comando(RegimeTributario.PRESUMIDO))

    assert resultado.saldo.excedeu_limite is True
    assert resultado.saldo.limite_apropriacao == Decimal("10.00")
    assert any("ultrapassa o limite" in aviso for aviso in resultado.avisos)


async def test_deve_nao_sinalizar_excedeu_limite_no_regime_real():
    fonte = FonteMovimentacoesSpedFake()
    fonte.cadastrar_bem(BemSped(cod_ind_bem="BEM-01", valor_total=Decimal("10000.00")))
    fonte.cadastrar_movimento(
        _movimento("BEM-01", TipoMovimentacaoCiap.IM, date(2026, 3, 15), "1800.00")
    )

    resultado = await _caso_de_uso(fonte).execute(_comando(RegimeTributario.REAL))

    assert resultado.saldo.excedeu_limite is False
    assert resultado.saldo.limite_apropriacao is None


async def test_deve_persistir_o_saldo_e_as_parcelas():
    fonte = FonteMovimentacoesSpedFake()
    fonte.cadastrar_bem(BemSped(cod_ind_bem="BEM-01", valor_total=Decimal("10000.00")))
    fonte.cadastrar_movimento(
        _movimento("BEM-01", TipoMovimentacaoCiap.IM, date(2026, 3, 15), "1800.00")
    )
    repositorio = RepositorioApuracaoCiapFake()

    await _caso_de_uso(fonte, repositorio=repositorio).execute(_comando())

    saldo = await repositorio.obter_saldo(cnpj=CNPJ, competencia=COMPETENCIA)
    assert saldo is not None
    assert saldo.saldo_final == Decimal("58.32")


async def test_deve_registrar_divergencia_de_conciliacao_com_o_g110():
    fonte = FonteMovimentacoesSpedFake()
    fonte.cadastrar_bem(BemSped(cod_ind_bem="BEM-01", valor_total=Decimal("10000.00")))
    fonte.cadastrar_movimento(
        _movimento("BEM-01", TipoMovimentacaoCiap.IM, date(2026, 3, 15), "1800.00")
    )
    fonte.cadastrar_saldo(
        SaldoSpedG110(
            competencia=COMPETENCIA,
            vl_bc_tot=Decimal("10000.00"),
            vl_icms=Decimal("500.00"),
        )
    )

    resultado = await _caso_de_uso(fonte).execute(_comando())

    assert resultado.conciliacao is not None
    assert resultado.conciliacao.diferenca == Decimal("-176.00")
    assert resultado.conciliacao.within_tolerancia is False
    assert any("Divergencia de conciliacao" in aviso for aviso in resultado.avisos)
