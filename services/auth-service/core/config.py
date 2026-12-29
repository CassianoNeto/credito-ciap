"""Configuracao do auth-service."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracoes(BaseSettings):
    """Configuracoes do auth-service.

    A chave de assinatura do JWT e a **mesma** do `api-gateway`: os dois
    precisam concordar em `iss` e `aud`.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    servico: str = Field(default="auth-service")
    ambiente: str = Field(default="desenvolvimento")
    host: str = Field(default="0.0.0.0")  # noqa: S104
    porta: int = Field(default=8000)

    database_url: str = Field(default="sqlite+aiosqlite:///./data/auth.sqlite")

    jwt_chave: str = Field(default="")
    jwt_algoritmo: str = Field(default="HS256")
    jwt_emissor: str = Field(default="http://localhost:8000/auth-service")
    jwt_audiencia: str = Field(default="credito-ciap")
    jwt_expiracao_minutos: int = Field(default=60)

    # Usuario administrador criado no bootstrap (apenas se o banco estiver vazio).
    admin_usuario: str = Field(default="")
    admin_senha: str = Field(default="")
    admin_nome: str = Field(default="Administrador")

    log_nivel: str = Field(default="INFO")
    log_formato_json: bool = Field(default=False)

    cors_origens: list[str] = Field(default_factory=lambda: ["http://localhost:4200"])


@lru_cache(maxsize=1)
def obter_configuracoes() -> Configuracoes:
    """Devolve a configuracao do servico (cacheada por processo)."""
    return Configuracoes()
