"""Configuracao do credit-service, lida do ambiente."""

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

    servico: str = Field(default="credit-service")
    ambiente: str = Field(default="desenvolvimento")
    host: str = Field(default="0.0.0.0")  # noqa: S104
    porta: int = Field(default=8000)

    diretorio_dados_credito: str = Field(
        default="./data/credito",
        description="Diretorio dos arquivos SQLite, um por CNPJ",
    )
    cache_engines_maximo: int = Field(
        default=32,
        description="Capacidade do cache LRU de engines SQLite abertos simultaneamente",
    )
    caminho_catalogo_parametros: str = Field(
        default="./data/credito/parametros-tributarios.sqlite",
        description="Banco do catalogo de parametros tributarios (por UF/regime)",
    )

    url_sped_service: str = Field(
        default="http://sped-service:8000",
        description="Endpoint base do sped-service (fonte do Bloco G)",
    )
    timeout_http_sped: float = Field(
        default=30.0,
        description="Timeout das chamadas ao sped-service, em segundos",
    )

    log_nivel: str = Field(default="INFO")
    log_formato_json: bool = Field(default=False)

    cors_origens: list[str] = Field(default_factory=lambda: ["http://localhost:4200"])


@lru_cache(maxsize=1)
def obter_configuracoes() -> Configuracoes:
    """Devolve a configuracao do servico (cacheada por processo)."""
    return Configuracoes()
