"""Port de persistencia dos usuarios."""

from __future__ import annotations

from typing import Protocol

from domain.entities.usuario import Usuario


class RepositorioUsuario(Protocol):
    """Le e grava os usuarios do escritorio."""

    async def obter_por_usuario(self, usuario: str) -> Usuario | None:
        """Devolve o usuario pelo nome de login, ou `None`."""
        ...

    async def obter_por_id(self, usuario_id: str) -> Usuario | None:
        """Devolve o usuario pelo identificador, ou `None`."""
        ...

    async def salvar(self, usuario: Usuario) -> None:
        """Grava o usuario (upsert por `usuario`)."""
        ...
