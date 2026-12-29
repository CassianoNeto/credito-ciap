"""Dependencias HTTP do api-gateway.

Resolvem o container de DI e a identidade do usuario corrente.
"""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from application.use_cases.encaminhar_requisicao import EncaminharRequisicaoUseCase
from core.container import Container
from domain.exceptions.autorizacao import TokenInvalido
from domain.value_objects.identidade import Identidade

esquema_bearer = HTTPBearer(auto_error=False)

CredenciaisDep = Annotated[HTTPAuthorizationCredentials | None, Depends(esquema_bearer)]


def obter_container(request: Request) -> Container:
    """Devolve o container de dependencias da aplicacao."""
    return cast(Container, request.app.state.container)


ContainerDep = Annotated[Container, Depends(obter_container)]


async def obter_identidade(container: ContainerDep, credenciais: CredenciaisDep) -> Identidade:
    """Resolve a identidade do usuario a partir do token Bearer.

    Levanta `TokenInvalido` quando o token e ausente ou invalido.
    """
    if credenciais is None or not credenciais.credentials:
        raise TokenInvalido("Token ausente")
    return await container.decodificador_token.decodificar(credenciais.credentials)


async def obter_identidade_opcional(
    container: ContainerDep, credenciais: CredenciaisDep
) -> Identidade | None:
    """Resolve a identidade quando houver token; `None` caso contrario.

    Usado nas rotas publicas (emissao de token).
    """
    if credenciais is None or not credenciais.credentials:
        return None
    return await container.decodificador_token.decodificar(credenciais.credentials)


def obter_encaminhar_requisicao(container: ContainerDep) -> EncaminharRequisicaoUseCase:
    """Resolve o caso de uso de encaminhamento a partir do container."""
    return container.encaminhar_requisicao


IdentidadeDep = Annotated[Identidade, Depends(obter_identidade)]
IdentidadeOpcionalDep = Annotated[Identidade | None, Depends(obter_identidade_opcional)]
EncaminharRequisicaoDep = Annotated[
    EncaminharRequisicaoUseCase, Depends(obter_encaminhar_requisicao)
]
