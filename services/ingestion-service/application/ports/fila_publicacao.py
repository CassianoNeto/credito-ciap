"""Port de publicacao de jobs no Redis Streams."""

from __future__ import annotations

from typing import Protocol

from contracts.ingestao.job_ingestao import JobIngestao


class FilaPublicacao(Protocol):
    """Publica jobs do ingestion-service no Redis Stream consumido pelo worker."""

    async def publicar(self, job: JobIngestao) -> str:
        """Publica o job no stream e devolve o `id_mensagem` gerado pelo Redis."""
        ...
