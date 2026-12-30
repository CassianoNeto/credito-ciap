"""Configuracao do ingestion-service, lida do ambiente.

Variaveis lidas (com defaults seguros para dev):
* `DATABASE_URL`       - banco SQLite exclusivo do servico.
* `REDIS_URL`          - Redis para a fila de publicacao.
* `MINIO_URL`          - endpoint do MinIO.
* `MINIO_ACCESS_KEY`/`MINIO_SECRET_KEY` - credenciais.
* `MINIO_PREFIXO_BUCKET` - prefixo do bucket por CNPJ (padrao `ciap`).
* `COMPANIES_SERVICE_URL` - URL do companies-service para validar CNPJ.
* `RATE_LIMIT_ARQUIVOS_POR_MINUTO` (5000) / `RATE_LIMIT_JANELA_SEGUNDOS` (60).
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracoes(BaseSettings):
    """Configuracoes do servico.

    Os segredos chegam **apenas** por variavel de ambiente. Nenhum valor
    padrao sensivel no codigo.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    servico: str = Field(default="ingestion-service")
    ambiente: str = Field(default="desenvolvimento")
    host: str = Field(default="0.0.0.0")  # noqa: S104
    porta: int = Field(default=8000)

    database_url: str = Field(
        default="sqlite+aiosqlite:///./data/ingestion.sqlite",
        description="URL do banco exclusivo deste servico",
    )
    database_echo: bool = Field(default=False)

    redis_url: str = Field(default="redis://localhost:6379/0", description="Redis para Streams")

    minio_url: str = Field(default="localhost:9000", description="Endpoint do MinIO (host:porta)")
    minio_secure: bool = Field(default=False, description="Se True, usa HTTPS")
    minio_access_key: str = Field(default="ciap")
    minio_secret_key: str = Field(default="ciap-dev-secret")
    minio_prefixo_bucket: str = Field(default="ciap", description="Prefixo do bucket por CNPJ")

    companies_service_url: str = Field(
        default="http://companies-service:8000",
        description="URL do companies-service para validar CNPJ",
    )

    rate_limit_arquivos_por_janela: int = Field(default=5_000)
    rate_limit_janela_segundos: int = Field(default=60)

    log_nivel: str = Field(default="INFO")
    log_formato_json: bool = Field(default=False)

    cors_origens: list[str] = Field(default_factory=lambda: ["http://localhost:4200"])


@lru_cache(maxsize=1)
def obter_configuracoes() -> Configuracoes:
    """Devolve a configuracao do servico (cacheada por processo)."""
    return Configuracoes()
