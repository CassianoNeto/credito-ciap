"""Testes de integracao dos endpoints OAuth do auth-service."""

from __future__ import annotations

import jwt
import pytest
from contracts.common.erros import ErroResponse
from httpx import AsyncClient

from core.container import Container
from domain.entities.usuario import Usuario
from tests.conftest import AUDIENCIA, CHAVE, EMISSOR

pytestmark = pytest.mark.integration


async def _cadastrar(container: Container, usuario: Usuario, senha: str) -> None:
    """Cadastra um usuario com o hash da senha."""
    await container.repositorio_usuario.salvar(
        Usuario(
            id=usuario.id,
            usuario=usuario.usuario,
            nome=usuario.nome,
            hash_senha=await container.verificador_senha.gerar(senha),
            papeis=usuario.papeis,
            carteira_cnpjs=usuario.carteira_cnpjs,
            ativo=usuario.ativo,
        )
    )


async def test_deve_emitir_token_para_credenciais_validas(
    client: AsyncClient, container: Container
) -> None:
    await _cadastrar(
        container,
        Usuario(
            id="u1",
            usuario="ana",
            nome="Ana Contadora",
            hash_senha="",
            papeis=frozenset({"CONTADOR"}),
            carteira_cnpjs=("12345678000195",),
        ),
        "senha-forte",
    )

    resposta = await client.post(
        "/oauth/token",
        json={"username": "ana", "password": "senha-forte"},
    )

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["token_type"] == "Bearer"  # noqa: S105 - tipo padrao do OAuth
    assert corpo["expires_in"] == 3600

    claims = jwt.decode(
        corpo["access_token"],
        CHAVE,
        algorithms=["HS256"],
        issuer=EMISSOR,
        audience=AUDIENCIA,
    )
    assert claims["sub"] == "u1"
    assert claims["roles"] == ["CONTADOR"]
    assert claims["carteira"] == ["12345678000195"]


async def test_deve_devolver_401_para_senha_incorreta(
    client: AsyncClient, container: Container
) -> None:
    await _cadastrar(
        container,
        Usuario(id="u1", usuario="ana", nome="Ana", hash_senha="", papeis=frozenset({"CONTADOR"})),
        "senha-forte",
    )

    resposta = await client.post("/oauth/token", json={"username": "ana", "password": "errada"})

    assert resposta.status_code == 401
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "CREDENCIAIS_INVALIDAS"


async def test_deve_devolver_401_para_usuario_inexistente(client: AsyncClient) -> None:
    resposta = await client.post("/oauth/token", json={"username": "ninguem", "password": "x"})

    assert resposta.status_code == 401
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "CREDENCIAIS_INVALIDAS"


async def test_deve_devolver_422_quando_a_credencial_e_incompleta(client: AsyncClient) -> None:
    resposta = await client.post("/oauth/token", json={"username": "ana"})

    assert resposta.status_code == 422
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "CREDENCIAL_INCOMPLETA"


async def test_deve_aceitar_o_formato_form_do_oidc(
    client: AsyncClient, container: Container
) -> None:
    await _cadastrar(
        container,
        Usuario(id="u1", usuario="ana", nome="Ana", hash_senha="", papeis=frozenset({"ADMIN"})),
        "senha-forte",
    )

    resposta = await client.post(
        "/oauth/token",
        data={"grant_type": "password", "username": "ana", "password": "senha-forte"},
    )

    assert resposta.status_code == 200
    assert resposta.json()["access_token"]


async def test_deve_expor_os_metadados_de_descoberta(client: AsyncClient) -> None:
    resposta = await client.get("/oauth/.well-known/openid-configuration")

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["issuer"] == EMISSOR
    assert corpo["grant_types_supported"] == ["password"]
