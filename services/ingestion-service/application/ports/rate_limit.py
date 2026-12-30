"""Port de rate limit por CNPJ."""

from __future__ import annotations

from typing import Protocol


class RateLimit(Protocol):
    """Controle de taxa de uploads por CNPJ (janela deslizante)."""

    async def permitido(self, cnpj: str) -> bool:
        """Informa se o proximo upload do CNPJ esta dentro do limite."""
        ...

    async def registrar(self, cnpj: str) -> None:
        """Registra um upload para o CNPJ na janela corrente."""
        ...
