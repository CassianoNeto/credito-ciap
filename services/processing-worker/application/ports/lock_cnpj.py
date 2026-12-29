"""Port de lock por CNPJ (Redis `SET NX PX`).

Garante **um unico** worker ativo por empresa: cada CNPJ tem o proprio banco
SQLite e, portanto, um unico escritor.
"""

from __future__ import annotations

from typing import Protocol


class LockCnpj(Protocol):
    """Lock distribuido por CNPJ."""

    async def adquirir(self, cnpj: str) -> bool:
        """Tenta adquirir o lock. `False` quando outro worker o detem."""
        ...

    async def renovar(self, cnpj: str) -> bool:
        """Renova o TTL do lock (heartbeat). `False` quando o lock foi perdido."""
        ...

    async def liberar(self, cnpj: str) -> None:
        """Libera o lock, se ainda for de posse."""
        ...
