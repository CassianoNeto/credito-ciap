"""Adapter de `FilaPublicacao` sobre Redis Streams.

Publica `JobIngestao` no stream `ciap:jobs` (consumido pelo `processing-worker`).
Cada job e uma entrada do stream serializada como hash (campos chave-valor).
"""

from __future__ import annotations

import json
import logging

from contracts.ingestao.job_ingestao import JobIngestao
from redis.asyncio import Redis

logger = logging.getLogger(__name__)

STREAM_PADRAO = "ciap:jobs"


class RedisFilaPublicacao:
    """Publicador de jobs do ingestion-service no Redis Streams."""

    def __init__(self, redis: Redis, *, stream: str = STREAM_PADRAO) -> None:
        self._redis = redis
        self._stream = stream

    async def publicar(self, job: JobIngestao) -> str:
        """Serializa o job como JSON e publica no stream. Devolve o id_mensagem."""
        payload = json.dumps(job.model_dump(mode="json"), ensure_ascii=False, default=str)
        id_mensagem = await self._redis.xadd(self._stream, {"payload": payload})
        if isinstance(id_mensagem, bytes):
            id_mensagem = id_mensagem.decode("ascii")
        logger.info(
            "JobIngestao publicado",
            extra={
                "stream": self._stream,
                "id_mensagem": id_mensagem,
                "job_id": job.job_id,
                "modo": job.modo.value,
                "cnpj": job.cnpj,
                "competencia": job.competencia,
            },
        )
        return id_mensagem
