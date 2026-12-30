"""Dependencias HTTP do ingestion-service.

Resolve o container de DI e injeta os casos de uso nos routers.
"""

from __future__ import annotations

from typing import Annotated, cast

from core.container import Container
from fastapi import Depends, Request

from application.use_cases.obter_arquivo import ObterArquivoUseCase, ObterLoteUseCase
from application.use_cases.registrar_arquivo import RegistrarArquivoUseCase


def obter_container(request: Request) -> Container:
    """Devolve o container de dependencias da aplicacao."""
    return cast(Container, request.app.state.container)


ContainerDep = Annotated[Container, Depends(obter_container)]


def obter_registrar_arquivo(container: ContainerDep) -> RegistrarArquivoUseCase:
    return container.registrar_arquivo


def obter_obter_arquivo(container: ContainerDep) -> ObterArquivoUseCase:
    return container.obter_arquivo


def obter_obter_lote(container: ContainerDep) -> ObterLoteUseCase:
    return container.obter_lote


RegistrarArquivoDep = Annotated[RegistrarArquivoUseCase, Depends(obter_registrar_arquivo)]
ObterArquivoDep = Annotated[ObterArquivoUseCase, Depends(obter_obter_arquivo)]
ObterLoteDep = Annotated[ObterLoteUseCase, Depends(obter_obter_lote)]
