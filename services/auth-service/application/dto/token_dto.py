"""DTOs de token (camada de aplicacao)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TokenEmitido:
    """Token de acesso emitido, no formato OIDC."""

    access_token: str
    token_type: str = "Bearer"  # noqa: S105 - tipo padrao do OAuth, nao e senha
    expires_in: int = 3600
    scope: str = ""
