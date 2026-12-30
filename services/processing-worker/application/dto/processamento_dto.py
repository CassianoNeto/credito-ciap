"""DTOs do processamento (camada de aplicacao).

Objetos puros: descrevem o job da fila, o resultado de uma etapa e o
progresso publicado. Nao carregam objetos de Redis, HTTP ou banco.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class ModoJob(StrEnum):
    """Granularidade do job publicado pela ingestao."""

    INDIVIDUAL = "INDIVIDUAL"
    LOTE = "LOTE"


@dataclass(frozen=True, slots=True)
class JobProcessamento:
    """Job da fila: uma empresa/competencia a processar.

    Derivado do `JobIngestao` publicado pelo ingestion-service no Redis
    Stream `ciap:jobs`. Suporta granularidade individual (1 arquivo) ou
    lote (N arquivos do mesmo cnpj+competencia).
    """

    job_id: str
    cnpj: str
    competencia: str
    tipo: str  # TipoArquivo.value: SPED_FISCAL | XML_ENTRADA
    modo: ModoJob
    idempotency_key: str
    trace_id: str
    storage_keys: tuple[str, ...] = field(default_factory=tuple)
    id_mensagem: str | None = None


@dataclass(frozen=True, slots=True)
class ResultadoEtapa:
    """Resultado da execucao de uma etapa do processamento."""

    itens_total: int = 0
    itens_processados: int = 0
    divergencias: int = 0
    mensagem: str | None = None
