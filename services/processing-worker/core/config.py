"""Configuracao do processing-worker."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracoes(BaseSettings):
    """Configuracoes do worker.

    O worker nao recebe requisicoes do usuario: le jobs da fila, processa e
    publica o progresso.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    servico: str = Field(default="processing-worker")
    ambiente: str = Field(default="desenvolvimento")

    redis_url: str = Field(default="redis://localhost:6379/0")
    stream_jobs: str = Field(default="ciap:jobs")
    grupo_consumidores: str = Field(default="ciap-workers")
    consumidor: str = Field(default="worker-1")
    canal_progresso: str = Field(default="ciap:progresso")

    data_dir: Path = Field(default=Path("./data"))
    porta_saude: int = Field(default=8010)

    worker_concorrencia: int = Field(default=8, ge=1, le=64)
    lock_ttl_segundos: int = Field(default=1800, ge=60)
    espera_consumo_segundos: float = Field(default=1.0, ge=0.1, le=30.0)
    tentativas_maximas: int = Field(default=3, ge=1, le=10)

    log_nivel: str = Field(default="INFO")
    log_formato_json: bool = Field(default=False)


@lru_cache(maxsize=1)
def obter_configuracoes() -> Configuracoes:
    """Devolve a configuracao do worker (cacheada por processo)."""
    return Configuracoes()
