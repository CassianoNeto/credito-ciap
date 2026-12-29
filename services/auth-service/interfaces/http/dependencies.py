"""Dependencias HTTP do auth-service.

Resolvem o container de DI e a credencial apresentada no login.
"""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import Depends, Request

from application.use_cases.emitir_token import EmitirTokenUseCase, RevogarTokenUseCase
from core.container import Container
from domain.value_objects.credencial import Credencial


def obter_container(request: Request) -> Container:
    """Devolve o container de dependencias da aplicacao."""
    return cast(Container, request.app.state.container)


ContainerDep = Annotated[Container, Depends(obter_container)]


async def obter_credencial(request: Request) -> Credencial:
    """Le a credencial do corpo da requisicao.

    Aceita o formato OIDC (`application/x-www-form-urlencoded`) e JSON — o
    SPA usa JSON.
    """
    tipo = request.headers.get("content-type", "")
    if "application/json" in tipo:
        dados = await request.json()
        usuario = str(dados.get("username", ""))
        senha = str(dados.get("password", ""))
    else:
        formulario = await request.form()
        usuario = str(formulario.get("username", ""))
        senha = str(formulario.get("password", ""))

    return Credencial(usuario=usuario, senha=senha)


CredencialDep = Annotated[Credencial, Depends(obter_credencial)]


def obter_emitir_token(container: ContainerDep) -> EmitirTokenUseCase:
    """Resolve o caso de uso de emissao de token."""
    return container.emitir_token


def obter_revogar_token(container: ContainerDep) -> RevogarTokenUseCase:
    """Resolve o caso de uso de revogacao de token."""
    return container.revogar_token


EmitirTokenDep = Annotated[EmitirTokenUseCase, Depends(obter_emitir_token)]
RevogarTokenDep = Annotated[RevogarTokenUseCase, Depends(obter_revogar_token)]
