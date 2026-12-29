"""Testes de integracao do repasse do gateway (autenticacao + RBAC + identidade)."""

from __future__ import annotations

import json

import pytest
from contracts.common.erros import ErroResponse
from httpx import AsyncClient

from tests.conftest import ProxyFalso, gerar_token

pytestmark = pytest.mark.integration


async def test_deve_devolver_401_quando_o_token_e_ausente(client: AsyncClient) -> None:
    resposta = await client.get("/api/v1/empresas")

    assert resposta.status_code == 401
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "TOKEN_INVALIDO"


async def test_deve_devolver_401_quando_o_token_esta_expirado(client: AsyncClient) -> None:
    resposta = await client.get(
        "/api/v1/empresas",
        headers={"Authorization": f"Bearer {gerar_token(expirado=True)}"},
    )

    assert resposta.status_code == 401
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "TOKEN_INVALIDO"


async def test_deve_encaminhar_a_requisicao_com_a_identidade_injetada(
    client: AsyncClient, proxy: ProxyFalso
) -> None:
    token = gerar_token(papeis=("CONTADOR",), carteira=["12345678000195"])

    resposta = await client.get(
        "/api/v1/empresas/12345678000195",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 200
    requisicao = proxy.requisicoes[0]
    assert requisicao.cabecalhos["X-User-Id"] == "usuario-1"
    assert requisicao.cabecalhos["X-User-Roles"] == "CONTADOR"
    assert requisicao.cabecalhos["X-User-Scope"] == "12345678000195"


async def test_deve_devolver_403_quando_o_papel_nao_permite_a_operacao(
    client: AsyncClient,
) -> None:
    token = gerar_token(papeis=("AUDITOR",))

    resposta = await client.post(
        "/api/v1/empresas",
        headers={"Authorization": f"Bearer {token}"},
        json={"cnpj": "12345678000195"},
    )

    assert resposta.status_code == 403
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "PERMISSAO_NEGADA"


async def test_deve_devolver_403_quando_o_papel_nao_permite_a_leitura(
    client: AsyncClient,
) -> None:
    token = gerar_token(papeis=("AUDITOR",))

    resposta = await client.get(
        "/api/v1/ingestao/arquivos",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 403
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "PERMISSAO_NEGADA"


async def test_deve_permitir_leitura_ao_perfil_de_auditoria(client: AsyncClient) -> None:
    token = gerar_token(papeis=("AUDITOR",))

    resposta = await client.get(
        "/api/v1/cruzamento/divergencias",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 200


async def test_deve_permitir_rota_publica_sem_token(client: AsyncClient, proxy: ProxyFalso) -> None:
    resposta = await client.post("/oauth/token", json={"username": "ana", "password": "segreda"})

    assert resposta.status_code == 200
    assert proxy.requisicoes[0].url == "http://auth-service:8000/oauth/token"


async def test_deve_encaminhar_o_corpo_da_requisicao(
    client: AsyncClient, proxy: ProxyFalso
) -> None:
    token = gerar_token(papeis=("CONTADOR",))

    resposta = await client.post(
        "/api/v1/empresas",
        headers={"Authorization": f"Bearer {token}"},
        json={"cnpj": "12345678000195"},
    )

    assert resposta.status_code == 200
    assert json.loads(proxy.requisicoes[0].corpo) == {"cnpj": "12345678000195"}
