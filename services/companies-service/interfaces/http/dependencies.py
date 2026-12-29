"""Dependencias HTTP do companies-service.

Resolvem o container de DI e o escopo de CNPJ do usuario corrente.
"""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import Depends, Header, Request

from application.use_cases.atualizar_empresa import AtualizarEmpresaUseCase
from application.use_cases.cadastrar_empresa import CadastrarEmpresaUseCase
from application.use_cases.listar_empresas import ListarEmpresasUseCase
from application.use_cases.obter_empresa import ObterEmpresaUseCase
from core.container import Container

# `*` no cabecalho `X-User-Scope` significa "carteira inteira".
ESCOPO_TOTAL = "*"


def obter_container(request: Request) -> Container:
    """Devolve o container de dependencias da aplicacao."""
    return cast(Container, request.app.state.container)


ContainerDep = Annotated[Container, Depends(obter_container)]


def obter_escopo_cnpjs(
    x_user_scope: Annotated[str | None, Header(alias="X-User-Scope")] = None,
) -> tuple[str, ...] | None:
    """Escopo de CNPJ do usuario, propagado pelo api-gateway.

    `None` ou `*` significa "sem restricao" (perfis administrativos).
    """
    if x_user_scope is None:
        return None
    cnpjs = [item.strip() for item in x_user_scope.split(",") if item.strip()]
    if not cnpjs or ESCOPO_TOTAL in cnpjs:
        return None
    return tuple(cnpjs)


def obter_cadastrar_empresa(container: ContainerDep) -> CadastrarEmpresaUseCase:
    """Resolve o caso de uso de cadastro a partir do container."""
    return container.cadastrar_empresa


def obter_atualizar_empresa(container: ContainerDep) -> AtualizarEmpresaUseCase:
    """Resolve o caso de uso de atualizacao a partir do container."""
    return container.atualizar_empresa


def obter_obter_empresa(container: ContainerDep) -> ObterEmpresaUseCase:
    """Resolve o caso de uso de consulta a partir do container."""
    return container.obter_empresa


def obter_listar_empresas(container: ContainerDep) -> ListarEmpresasUseCase:
    """Resolve o caso de uso de listagem a partir do container."""
    return container.listar_empresas


EscopoCnpjsDep = Annotated[tuple[str, ...] | None, Depends(obter_escopo_cnpjs)]

CadastrarEmpresaDep = Annotated[CadastrarEmpresaUseCase, Depends(obter_cadastrar_empresa)]
AtualizarEmpresaDep = Annotated[AtualizarEmpresaUseCase, Depends(obter_atualizar_empresa)]
ObterEmpresaDep = Annotated[ObterEmpresaUseCase, Depends(obter_obter_empresa)]
ListarEmpresasDep = Annotated[ListarEmpresasUseCase, Depends(obter_listar_empresas)]
