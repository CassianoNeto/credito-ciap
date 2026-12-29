"""Port de fila de trabalhos (Redis Streams)."""

from __future__ import annotations

from typing import Protocol

from application.dto.processamento_dto import JobProcessamento


class FilaTrabalho(Protocol):
    """Consome jobs de processamento por empresa."""

    async def consumir(
        self, *, limite: int = 10, espera_segundos: float = 1.0
    ) -> list[JobProcessamento]:
        """Devolve os jobs disponiveis (bloqueante ate `espera_segundos`)."""
        ...

    async def confirmar(self, job: JobProcessamento) -> None:
        """Confirma (ack) o job processado."""
        ...
