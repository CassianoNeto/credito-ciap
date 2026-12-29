"""Configuracao do api-gateway."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracoes(BaseSettings):
    """Configuracoes do gateway.

    A chave de assinatura do JWT chega **apenas** por variavel de ambiente.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    servico: str = Field(default="api-gateway")
    ambiente: str = Field(default="desenvolvimento")
    host: str = Field(default="0.0.0.0")  # noqa: S104
    porta: int = Field(default=8080)

    jwt_chave: str = Field(default="", description="Chave de assinatura do JWT (HS256)")
    jwt_algoritmo: str = Field(default="HS256")
    jwt_emissor: str = Field(default="http://localhost:8000/auth-service")
    jwt_audiencia: str = Field(default="credito-ciap")
    jwt_expiracao_minutos: int = Field(default=60)

    auth_service_url: str = Field(default="http://auth-service:8000")
    companies_service_url: str = Field(default="http://companies-service:8000")
    ingestion_service_url: str = Field(default="http://ingestion-service:8000")
    analytics_service_url: str = Field(default="http://analytics-service:8000")
    credit_service_url: str = Field(default="http://credit-service:8000")
    matching_service_url: str = Field(default="http://matching-service:8000")
    sped_service_url: str = Field(default="http://sped-service:8000")
    xml_service_url: str = Field(default="http://xml-service:8000")
    notification_service_url: str = Field(default="http://notification-service:8000")

    taxa_requisicoes_por_minuto: int = Field(default=600)
    timeout_proxy_segundos: float = Field(default=30.0)

    log_nivel: str = Field(default="INFO")
    log_formato_json: bool = Field(default=False)

    cors_origens: list[str] = Field(default_factory=lambda: ["http://localhost:4200"])


@lru_cache(maxsize=1)
def obter_configuracoes() -> Configuracoes:
    """Devolve a configuracao do gateway (cacheada por processo)."""
    return Configuracoes()
