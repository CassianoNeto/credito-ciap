"""Decodificador de JWT (HS256) - adapter da port `DecodificadorToken`.

A porta permite trocar este adapter por um cliente OIDC (IdP externo) sem
alterar dominio, casos de uso ou rotas.
"""

from __future__ import annotations

import logging

import jwt

from domain.exceptions.autorizacao import TokenInvalido
from domain.value_objects.identidade import PAPEIS, Identidade

logger = logging.getLogger(__name__)


class DecodificadorJwtHs256:
    """Decodifica tokens JWT assinados com HMAC.

    Exige `exp`, `iss` e `sub`. O escopo de carteira vem da claim
    `carteira` (lista de CNPJs); ausente, o usuario enxerga a carteira toda.
    """

    def __init__(self, *, chave: str, algoritmo: str, emissor: str, audiencia: str) -> None:
        self._chave = chave
        self._algoritmo = algoritmo
        self._emissor = emissor
        self._audiencia = audiencia

    async def decodificar(self, token: str) -> Identidade:
        """Decodifica o token e devolve a identidade do usuario."""
        if not self._chave:
            raise TokenInvalido("Chave de assinatura nao configurada")

        try:
            payload = jwt.decode(
                token,
                self._chave,
                algorithms=[self._algoritmo],
                issuer=self._emissor,
                audience=self._audiencia,
                options={"require": ["exp", "iss", "sub"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise TokenInvalido("Token expirado") from exc
        except jwt.InvalidTokenError as exc:
            logger.warning("token rejeitado", extra={"motivo": str(exc)})
            raise TokenInvalido() from exc

        return self._construir_identidade(payload)

    def _construir_identidade(self, payload: dict[str, object]) -> Identidade:
        """Monta a identidade a partir das claims do token."""
        papeis_brutos = payload.get("roles")
        papeis = (
            frozenset(str(papel) for papel in papeis_brutos if isinstance(papel, str))
            if isinstance(papeis_brutos, list)
            else frozenset()
        )
        if not papeis:
            raise TokenInvalido("Token sem papeis")

        carteira = payload.get("carteira")
        escopo_cnpjs = tuple(str(cnpj) for cnpj in carteira) if isinstance(carteira, list) else None

        return Identidade(
            usuario_id=str(payload["sub"]),
            papeis=papeis & PAPEIS,
            escopo_cnpjs=escopo_cnpjs,
        )
