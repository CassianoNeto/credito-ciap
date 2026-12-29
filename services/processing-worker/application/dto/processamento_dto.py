"""DTOs do processamento (camada de aplicacao).

Objetos puros: descrevem o job da fila, o resultado de uma etapa e o
progresso publicado. Nao carregam objetos de Redis, HTTP ou banco.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class JobProcessamento:
    """Job da fila: uma empresa/competencia a processar."""

    cnpj: str
    competencia: str
    idempotency_key: str
    trace_id: str
    tipos_arquivo: tuple[str, ...] = field(default_factory=tuple)
    id_mensagem: str | None = None


@dataclass(frozen=True, slots=True)
class ResultadoEtapa:
    """Resultado da execucao de uma etapa do processamento."""

    itens_total: int = 0
    itens_processados: int = 0
    divergencias: int = 0
    mensagem: str | None = None
