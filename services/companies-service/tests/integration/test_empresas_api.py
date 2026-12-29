"""Testes de integracao da API HTTP do companies-service."""

from __future__ import annotations

import pytest
from contracts.common.erros import ErroResponse
from httpx import AsyncClient

from tests.factories.cnpj_factory import cnpj_de_indice, cnpj_valido

pytestmark = pytest.mark.integration

CNPJ_EXEMPLO = cnpj_valido("123456780001")
CNPJ_INEXISTENTE = cnpj_valido("999999990001")


async def test_deve_cadastrar_e_consultar_empresa(client: AsyncClient) -> None:
    resposta = await client.post(
        "/api/v1/empresas",
        json={
            "cnpj": CNPJ_EXEMPLO,
            "razao_social": "Industria Exemplo LTDA",
            "uf": "SP",
            "municipio": "Sao Paulo",
            "regime_tributario": "REAL",
        },
    )

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["cnpj"] == CNPJ_EXEMPLO
    assert corpo["regime_tributario"] == "REAL"

    consulta = await client.get(f"/api/v1/empresas/{CNPJ_EXEMPLO}")
    assert consulta.status_code == 200
    assert consulta.json()["razao_social"] == "Industria Exemplo LTDA"


async def test_deve_devolver_404_para_empresa_inexistente(client: AsyncClient) -> None:
    resposta = await client.get(f"/api/v1/empresas/{CNPJ_INEXISTENTE}")

    assert resposta.status_code == 404
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "EMPRESA_NAO_ENCONTRADA"


async def test_deve_devolver_422_para_cnpj_invalido(client: AsyncClient) -> None:
    resposta = await client.get("/api/v1/empresas/12345678000100")

    assert resposta.status_code == 422
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "CNPJ_INVALIDO"


async def test_deve_devolver_409_para_cnpj_duplicado(client: AsyncClient) -> None:
    payload = {
        "cnpj": CNPJ_EXEMPLO,
        "razao_social": "Industria Exemplo LTDA",
        "uf": "SP",
        "municipio": "Sao Paulo",
        "regime_tributario": "REAL",
    }
    await client.post("/api/v1/empresas", json=payload)

    resposta = await client.post("/api/v1/empresas", json=payload)

    assert resposta.status_code == 409
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "EMPRESA_JA_CADASTRADA"


async def test_deve_listar_empresas_com_paginacao(client: AsyncClient) -> None:
    for indice in range(3):
        await client.post(
            "/api/v1/empresas",
            json={
                "cnpj": cnpj_de_indice(indice),
                "razao_social": f"Empresa {indice} LTDA",
                "uf": "SP",
                "municipio": "Sao Paulo",
                "regime_tributario": "REAL",
            },
        )

    resposta = await client.get("/api/v1/empresas", params={"pagina": 1, "tamanho": 2})

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert len(corpo["itens"]) == 2
    assert corpo["total"] >= 3


async def test_deve_atualizar_empresa(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/empresas",
        json={
            "cnpj": CNPJ_EXEMPLO,
            "razao_social": "Industria Exemplo LTDA",
            "uf": "SP",
            "municipio": "Sao Paulo",
            "regime_tributario": "REAL",
        },
    )

    resposta = await client.patch(
        f"/api/v1/empresas/{CNPJ_EXEMPLO}",
        json={"regime_tributario": "PRESUMIDO", "situacao": "SUSPENSA"},
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["regime_tributario"] == "PRESUMIDO"
    assert corpo["situacao"] == "SUSPENSA"


async def test_deve_restringir_a_listagem_ao_escopo_de_cnpj_do_usuario(
    client: AsyncClient,
) -> None:
    for indice in range(2):
        await client.post(
            "/api/v1/empresas",
            json={
                "cnpj": cnpj_de_indice(indice),
                "razao_social": f"Empresa {indice} LTDA",
                "uf": "SP",
                "municipio": "Sao Paulo",
                "regime_tributario": "REAL",
            },
        )

    resposta = await client.get(
        "/api/v1/empresas",
        headers={"X-User-Scope": cnpj_de_indice(0)},
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["total"] == 1
    assert corpo["itens"][0]["cnpj"] == cnpj_de_indice(0)


async def test_deve_listar_toda_a_carteira_quando_o_escopo_e_total(client: AsyncClient) -> None:
    for indice in range(2):
        await client.post(
            "/api/v1/empresas",
            json={
                "cnpj": cnpj_de_indice(indice),
                "razao_social": f"Empresa {indice} LTDA",
                "uf": "SP",
                "municipio": "Sao Paulo",
                "regime_tributario": "REAL",
            },
        )

    resposta = await client.get("/api/v1/empresas", headers={"X-User-Scope": "*"})

    assert resposta.status_code == 200
    assert resposta.json()["total"] == 2
