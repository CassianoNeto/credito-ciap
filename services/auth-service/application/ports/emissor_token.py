"""Port de emissao e revogacao de tokens."""

from __future__ import annotations

from typing import Protocol

from application.dto.token_dto import TokenEmitido
from domain.entities.usuario import Usuario


class EmissorToken(Protocol):
    """Emite tokens de acesso e controla a revogacao."""

    async def emitir(self, usuario: Usuario) -> TokenEmitido:
        """Emite o token de acesso do usuario."""
        ...

    async def revogar(self, token: str) -> None:
        """Revoga o token (best effort)."""
        ...

    async def esta_revogado(self, token: str) -> bool:
        """Informa se o token foi revogado."""
        ...
