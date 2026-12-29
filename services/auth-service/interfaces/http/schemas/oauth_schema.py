"""Schemas HTTP do auth-service (formato OIDC)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class TokenResponse(BaseModel):
    """Resposta do endpoint de token (formato OIDC `token` response)."""

    model_config = ConfigDict(frozen=True)

    access_token: str
    token_type: str = Field(default="Bearer")
    expires_in: int = Field(default=3600, description="Segundos ate a expiracao")
    scope: str = Field(default="")


class RevogacaoResponse(BaseModel):
    """Resposta do endpoint de revogacao."""

    model_config = ConfigDict(frozen=True)

    revogado: bool = True
    mensagem: str = "Token revogado"


class OpenIdConfiguration(BaseModel):
    """Metadados de descoberta do provedor (OIDC discovery)."""

    model_config = ConfigDict(frozen=True)

    issuer: str
    token_endpoint: str
    revocation_endpoint: str
    grant_types_supported: list[str] = Field(default_factory=lambda: ["password"])
    response_types_supported: list[str] = Field(default_factory=lambda: ["token"])
    subject_types_supported: list[str] = Field(default_factory=lambda: ["public"])
    token_endpoint_auth_methods_supported: list[str] = Field(default_factory=lambda: ["none"])
    id_token_signing_alg_values_supported: list[str] = Field(default_factory=lambda: ["HS256"])
    scopes_supported: list[str] = Field(default_factory=list)
