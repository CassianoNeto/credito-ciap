"""Port de decodificacao de token.

O gateway hoje decodifica JWT HS256. A porta existe para que a troca por um
IdP externo (OIDC) seja **transparente**: implementa-se outro adapter em
`infrastructure/security/` sem tocar no dominio nem nos casos de uso.
"""

from __future__ import annotations

from typing import Protocol

from domain.value_objects.identidade import Identidade


class DecodificadorToken(Protocol):
    """Decodifica um token portador em uma identidade de usuario."""

    async def decodificar(self, token: str) -> Identidade:
        """Devolve a identidade do token.

        Levanta `TokenInvalido` quando o token nao pode ser aceito.
        """
        ...
