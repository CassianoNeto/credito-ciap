"""Emissor de tokens JWT (HS256).

As claims seguem o contrato do `api-gateway`:

- `sub`: identificador do usuario;
- `iss` / `aud`: emissor e audiencia, **iguais** aos do gateway;
- `roles`: papeis do usuario;
- `carteira`: lista de CNPJs visiveis (ausente = carteira inteira).

A revogacao e **best effort** (memoria do processo): tokens curtos (60 min)
limitam o risco. Com multiplas instancias, a lista de revogados deve ir para
o Redis.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import jwt

from application.dto.token_dto import TokenEmitido
from domain.entities.usuario import Usuario

logger = logging.getLogger(__name__)

CLAIM_ROLES = "roles"
CLAIM_CARTEIRA = "carteira"


class JwtEmissor:
    """Emite e revoga tokens de acesso."""

    def __init__(
        self,
        *,
        chave: str,
        algoritmo: str = "HS256",
        emissor: str = "http://localhost:8000/auth-service",
        audiencia: str = "credito-ciap",
        expiracao_minutos: int = 60,
    ) -> None:
        self._chave = chave
        self._algoritmo = algoritmo
        self._emissor = emissor
        self._audiencia = audiencia
        self._expiracao = expiracao_minutos
        self._revogados: set[str] = set()

    async def emitir(self, usuario: Usuario) -> TokenEmitido:
        """Emite o token de acesso do usuario."""
        agora = datetime.now(UTC)
        expira_em = agora + timedelta(minutes=self._expiracao)

        payload: dict[str, object] = {
            "sub": usuario.id,
            "iss": self._emissor,
            "aud": self._audiencia,
            "iat": agora,
            "exp": expira_em,
            CLAIM_ROLES: sorted(usuario.papeis_efetivos),
        }
        if usuario.carteira_cnpjs is not None:
            payload[CLAIM_CARTEIRA] = list(usuario.carteira_cnpjs)

        token = jwt.encode(payload, self._chave, algorithm=self._algoritmo)
        return TokenEmitido(
            access_token=token,
            token_type="Bearer",  # noqa: S106 - tipo padrao do OAuth, nao e senha
            expires_in=self._expiracao * 60,
            scope=" ".join(sorted(usuario.papeis_efetivos)),
        )

    async def revogar(self, token: str) -> None:
        """Registra o token como revogado."""
        self._revogados.add(token)

    async def esta_revogado(self, token: str) -> bool:
        """Informa se o token consta na lista de revogados."""
        return token in self._revogados
