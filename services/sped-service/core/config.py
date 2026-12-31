"""Configuracao do sped-service, lida do ambiente."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracoes(BaseSettings):
    """Configuracoes do servico.

    Os segredos chegam **apenas** por variavel de ambiente. Nenhum valor padrao
    sensivel no codigo.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    servico: str = Field(default="sped-service")
    ambiente: str = Field(default="desenvolvimento")
    host: str = Field(default="0.0.0.0")  # noqa: S104
    porta: int = Field(default=8000)

    database_url: str = Field(
        default="sqlite+aiosqlite:///./data/sped-service.sqlite",
        description="URL do banco exclusivo deste servico",
    )
    database_echo: bool = Field(default=False)

    diretorio_dados_sped: str = Field(
        default="./data/sped",
        description="Diretorio onde ficam os arquivos SQLite por CNPJ (sped-{cnpj}.sqlite)",
    )
    cache_engines_maximo: int = Field(
        default=32,
        ge=1,
        description="Capacidade do cache LRU de engines SQLite abertos simultaneamente",
    )

    minio_url: str = Field(
        default="localhost:9000",
        description="Endpoint do MinIO no formato host:porta",
    )
    minio_secure: bool = Field(default=False, description="Se True, usa HTTPS para o MinIO")
    minio_access_key: str = Field(default="ciap")
    minio_secret_key: str = Field(default="ciap-dev-secret")
    minio_prefixo_bucket: str = Field(
        default="ciap",
        description="Prefixo do bucket por CNPJ (o bucket final e {prefixo}-{cnpj})",
    )

    log_nivel: str = Field(default="INFO")
    log_formato_json: bool = Field(default=False)

    cors_origens: list[str] = Field(default_factory=lambda: ["http://localhost:4200"])


@lru_cache(maxsize=1)
def obter_configuracoes() -> Configuracoes:
    """Devolve a configuracao do servico (cacheada por processo)."""
    return Configuracoes()
