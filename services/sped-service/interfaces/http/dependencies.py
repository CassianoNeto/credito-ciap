"""Dependencias HTTP do sped-service.

Resolve o container de DI a partir do estado da aplicacao. Os routers
usam `Depends(...)` para receber os casos de uso prontos.
"""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import Depends, Request

from application.ports.repositorio import BuscadorBytesArquivo
from application.use_cases.obter_bens_cnpj import ObterBensCnpjUseCase
from application.use_cases.parsear_arquivo_sped import ParsearArquivoSpedUseCase
from core.container import Container


def obter_container(request: Request) -> Container:
    """Devolve o container de dependencias da aplicacao."""
    return cast(Container, request.app.state.container)


ContainerDep = Annotated[Container, Depends(obter_container)]


def obter_parsear_arquivo(container: ContainerDep) -> ParsearArquivoSpedUseCase:
    """Resolve o caso de uso de parse a partir do container."""
    return container.parsear_arquivo


def obter_obter_bens(container: ContainerDep) -> ObterBensCnpjUseCase:
    """Resolve o caso de uso de consulta de bens a partir do container."""
    return container.obter_bens


def obter_buscador_bytes(container: ContainerDep) -> BuscadorBytesArquivo:
    """Resolve o buscador de bytes do storage (injetado no router)."""
    return container.buscador_bytes_arquivo


BuscadorBytesDep = Annotated[BuscadorBytesArquivo, Depends(obter_buscador_bytes)]

ParsearArquivoSpedDep = Annotated[ParsearArquivoSpedUseCase, Depends(obter_parsear_arquivo)]
ObterBensCnpjDep = Annotated[ObterBensCnpjUseCase, Depends(obter_obter_bens)]
