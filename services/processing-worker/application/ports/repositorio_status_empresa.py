"""Port de persistencia do status de processamento (um arquivo SQLite por CNPJ)."""

from __future__ import annotations

from typing import Protocol

from domain.entities.status_empresa import StatusEmpresa


class RepositorioStatusEmpresa(Protocol):
    """Le e grava o status do processamento por empresa."""

    async def obter(self, cnpj: str) -> StatusEmpresa | None:
        """Devolve o status da empresa, ou `None` se ainda nao existe."""
        ...

    async def salvar(self, status: StatusEmpresa) -> None:
        """Grava o status (upsert por CNPJ)."""
        ...
