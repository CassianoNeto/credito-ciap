"""Port de validacao da existencia da empresa no cadastro (companies-service)."""

from __future__ import annotations

from typing import Protocol


class ValidadorEmpresa(Protocol):
    """Confere se um CNPJ esta cadastrado no `companies-service`.

    Implementacao em `infrastructure/adapters/http_empresas.py` faz uma
    chamada HTTP ao `GET /api/v1/empresas/{cnpj}` (autenticada pelo
    `X-User-Id`/`X-User-Roles` propagados pelo gateway).
    """

    async def empresa_existe(self, cnpj: str) -> bool:
        """Devolve `True` se a empresa existe e esta ativa na carteira."""
        ...
