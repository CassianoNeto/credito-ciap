"""Dependencias das rotas HTTP do credit-service.

Resolvem o container do app e os casos de uso a partir dele. Nenhuma rota
constroi dependencias - a composicao acontece em `core/container.py`.
"""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import Depends, Request

from application.use_cases.apurar_ciap import ApurarCiapUseCase
from core.container import Container


def obter_container(request: Request) -> Container:
    """Container montado no startup do app."""
    return cast(Container, request.app.state.container)


def obter_apurar_ciap(
    container: Annotated[Container, Depends(obter_container)],
) -> ApurarCiapUseCase:
    """Caso de uso de apuracao do credito."""
    return container.apurar_ciap


ApurarCiapDep = Annotated[ApurarCiapUseCase, Depends(obter_apurar_ciap)]
ContainerDep = Annotated[Container, Depends(obter_container)]

__all__ = ["ApurarCiapDep", "ContainerDep", "obter_apurar_ciap", "obter_container"]
