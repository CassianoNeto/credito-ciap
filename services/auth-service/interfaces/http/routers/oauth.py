"""Rotas OAuth/OIDC do auth-service.

`POST /oauth/token`    — emite o token de acesso (grant `password`).
`POST /oauth/revoke`   — revoga o token.
`GET  /oauth/.well-known/openid-configuration` — metadados de descoberta.
"""

from __future__ import annotations

import logging
from typing import cast

from fastapi import APIRouter, Request, status

from core.config import Configuracoes
from interfaces.http.dependencies import CredencialDep, EmitirTokenDep, RevogarTokenDep
from interfaces.http.schemas.oauth_schema import (
    OpenIdConfiguration,
    RevogacaoResponse,
    TokenResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/oauth", tags=["oauth"])


@router.post("/token", response_model=TokenResponse)
async def emitir_token(credencial: CredencialDep, caso_de_uso: EmitirTokenDep) -> TokenResponse:
    """Autentica o usuario e devolve o token de acesso."""
    token = await caso_de_uso.execute(credencial)
    return TokenResponse(
        access_token=token.access_token,
        token_type=token.token_type,
        expires_in=token.expires_in,
        scope=token.scope,
    )


@router.post("/revoke", response_model=RevogacaoResponse, status_code=status.HTTP_200_OK)
async def revogar_token(request: Request, caso_de_uso: RevogarTokenDep) -> RevogacaoResponse:
    """Revoga o token informado no corpo (`token`) ou no cabecalho."""
    token = ""
    tipo = request.headers.get("content-type", "")
    if "application/json" in tipo:
        dados = await request.json()
        token = str(dados.get("token", ""))
    else:
        formulario = await request.form()
        token = str(formulario.get("token", ""))

    if not token:
        cabecalho = request.headers.get("authorization", "")
        token = cabecalho.removeprefix("Bearer ").strip()

    await caso_de_uso.execute(token)
    return RevogacaoResponse()


@router.get("/.well-known/openid-configuration", response_model=OpenIdConfiguration)
async def openid_configuration(request: Request) -> OpenIdConfiguration:
    """Metadados de descoberta do provedor."""
    config = cast(Configuracoes, request.app.state.configuracoes)
    base = str(request.base_url).rstrip("/")
    return OpenIdConfiguration(
        issuer=config.jwt_emissor,
        token_endpoint=f"{base}/oauth/token",
        revocation_endpoint=f"{base}/oauth/revoke",
    )
