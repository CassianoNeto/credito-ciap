"""Testes do caso de uso `ObterBensCnpjUseCase`."""

from __future__ import annotations

from datetime import date

import pytest

from application.dto.sped_dto import ObterBensCnpjComando
from application.use_cases.obter_bens_cnpj import ObterBensCnpjUseCase
from tests.unit.application.fakes import RepositorioRegistrosSpedFake


@pytest.mark.asyncio
async def test_deve_devolver_tuplas_vazias_quando_cnpj_nao_tem_dados() -> None:
    """CNPJ sem nada persistido deve devolver tuplas vazias."""
    repo = RepositorioRegistrosSpedFake()
    caso = ObterBensCnpjUseCase(repositorio=repo)

    resultado = await caso.execute(
        ObterBensCnpjComando(cnpj="12345678000199", competencia="2026-03")
    )

    assert resultado.cnpj == "12345678000199"
    assert resultado.competencia == "2026-03"
    assert resultado.bens_cadastro == ()
    assert resultado.movimentos == ()
    assert resultado.saldos_ciap == ()


@pytest.mark.asyncio
async def test_deve_listar_bens_movimentos_e_saldos_do_cnpj() -> None:
    """Quando o repositorio tem dados, o caso de uso deve devolver tudo."""
    repo = RepositorioRegistrosSpedFake()
    # Simula dados persistidos (injeta direto nos mapas do fake).
    from application.dto.sped_dto import (
        BemCadastroResumo,
        BemMovimentoResumo,
        CiapSaldoResumo,
    )

    repo.bens_por_cnpj["12345678000199"] = [
        BemCadastroResumo(
            cod_ind_bem="BEM001",
            descr_item="NOBREAK",
            tip_item="03",
            ncm="85044090",
            vl_item="1850.00",
        ),
    ]
    repo.movs_por_cnpj["12345678000199"] = [
        BemMovimentoResumo(
            cod_ind_bem="BEM001",
            tipo_mov="IM",
            dt_mov=date(2026, 3, 15),
            vl_imob_icms_op="1800.00",
        ),
    ]
    repo.saldos_por_cnpj["12345678000199"] = [
        CiapSaldoResumo(
            competencia="2026-03",
            vl_bc_tot="10000.00",
            vl_icms="1800.00",
            cod_pis="01",
            cod_cofins="01",
        ),
    ]

    caso = ObterBensCnpjUseCase(repositorio=repo)
    resultado = await caso.execute(
        ObterBensCnpjComando(cnpj="12345678000199", competencia="2026-03")
    )

    assert len(resultado.bens_cadastro) == 1
    assert resultado.bens_cadastro[0].cod_ind_bem == "BEM001"
    assert len(resultado.movimentos) == 1
    assert resultado.movimentos[0].tipo_mov == "IM"
    assert len(resultado.saldos_ciap) == 1
    assert resultado.saldos_ciap[0].vl_icms == "1800.00"
