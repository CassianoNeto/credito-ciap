"""Testes de integracao HTTP do credit-service.

Subem a aplicacao FastAPI com o container apontando para um diretorio
temporario e a fonte do Bloco G em memoria. O SQLite e real.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import httpx

from application.ports.credito import BemSped
from domain.entities.movimentacao_bem import MovimentacaoBem
from domain.value_objects.competencia import Competencia
from domain.value_objects.tipo_movimentacao import TipoMovimentacaoCiap
from tests.conftest import CNPJ_TESTE, COMPETENCIA_TESTE


def _valor(dado: dict) -> Decimal:
    """Extrai o Decimal do envelope `Money` do contrato (`{"valor": "..."}`)."""
    return Decimal(dado["valor"])


def _cadastrar_bem(fonte_sped) -> None:
    fonte_sped.cadastrar_bem(BemSped(cod_ind_bem="BEM-01", valor_total=Decimal("10000.00")))
    fonte_sped.cadastrar_movimento(
        MovimentacaoBem(
            cod_ind_bem="BEM-01",
            tipo=TipoMovimentacaoCiap.IM,
            data=date(2026, 3, 15),
            competencia=Competencia(2026, 3),
            valor_icms=Decimal("1800.00"),
        )
    )


async def test_deve_apurar_o_credito_e_devolver_o_saldo(client: httpx.AsyncClient, fonte_sped):
    _cadastrar_bem(fonte_sped)

    resposta = await client.post(
        f"/api/v1/credito/{CNPJ_TESTE}/apurar",
        params={"competencia": COMPETENCIA_TESTE, "uf": "SP", "regime": "REAL"},
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["cnpj"] == CNPJ_TESTE
    assert _valor(corpo["saldo"]["saldo_final"]) == Decimal("58.32")
    assert _valor(corpo["saldo"]["entradas"]) == Decimal("324.00")
    assert len(corpo["parcelas"]) == 1
    assert _valor(corpo["parcelas"][0]["valor"]) == Decimal("6.75")
    assert corpo["saldo"]["excedeu_limite"] is False


async def test_deve_devolver_o_saldo_apurado(client: httpx.AsyncClient, fonte_sped):
    _cadastrar_bem(fonte_sped)
    await client.post(
        f"/api/v1/credito/{CNPJ_TESTE}/apurar",
        params={"competencia": COMPETENCIA_TESTE, "uf": "SP", "regime": "REAL"},
    )

    resposta = await client.get(
        f"/api/v1/credito/{CNPJ_TESTE}/saldo",
        params={"competencia": COMPETENCIA_TESTE},
    )

    assert resposta.status_code == 200
    assert _valor(resposta.json()["saldo_final"]) == Decimal("58.32")


async def test_deve_devolver_404_quando_a_competencia_nao_foi_apurada(
    client: httpx.AsyncClient,
):
    resposta = await client.get(
        f"/api/v1/credito/{CNPJ_TESTE}/saldo",
        params={"competencia": COMPETENCIA_TESTE},
    )

    assert resposta.status_code == 404
    assert resposta.json()["codigo"] == "SALDO_NAO_APURADO"


async def test_deve_listar_as_parcelas_apropriadas(client: httpx.AsyncClient, fonte_sped):
    _cadastrar_bem(fonte_sped)
    await client.post(
        f"/api/v1/credito/{CNPJ_TESTE}/apurar",
        params={"competencia": COMPETENCIA_TESTE, "uf": "SP", "regime": "REAL"},
    )

    resposta = await client.get(
        f"/api/v1/credito/{CNPJ_TESTE}/parcelas",
        params={"competencia": COMPETENCIA_TESTE},
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert len(corpo) == 1
    assert corpo[0]["codigo"] == "BEM-01"
    assert corpo[0]["numero"] == 1


async def test_deve_devolver_o_extrato_do_periodo(client: httpx.AsyncClient, fonte_sped):
    _cadastrar_bem(fonte_sped)
    await client.post(
        f"/api/v1/credito/{CNPJ_TESTE}/apurar",
        params={"competencia": COMPETENCIA_TESTE, "uf": "SP", "regime": "REAL"},
    )

    resposta = await client.get(
        f"/api/v1/credito/{CNPJ_TESTE}/extrato",
        params={"de_competencia": "2026-01", "ate_competencia": "2026-12"},
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert len(corpo["parcelas"]) == 1
    assert Decimal(corpo["total"]) == Decimal("6.75")


async def test_deve_recusar_competencia_invalida(client: httpx.AsyncClient):
    resposta = await client.post(
        f"/api/v1/credito/{CNPJ_TESTE}/apurar",
        params={"competencia": "2026-13", "uf": "SP", "regime": "REAL"},
    )

    assert resposta.status_code == 422
