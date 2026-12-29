"""Fila de trabalhos em Redis Streams (grupo de consumidores).

Cada job e uma entrada do stream. O worker confirma (`XACK`) somente depois
de concluir o processamento: um worker que cai deixa o job pendente, e outro
consumer do mesmo grupo assume.
"""

from __future__ import annotations

import logging
from typing import cast

from redis.asyncio import Redis
from redis.exceptions import ResponseError

from application.dto.processamento_dto import JobProcessamento

logger = logging.getLogger(__name__)

STREAM_PADRAO = "ciap:jobs"
GRUPO_PADRAO = "ciap-workers"


class RedisFilaTrabalho:
    """Consumer de jobs no Redis Streams."""

    def __init__(
        self,
        redis: Redis,
        *,
        stream: str = STREAM_PADRAO,
        grupo: str = GRUPO_PADRAO,
        consumidor: str = "worker-1",
    ) -> None:
        self._redis = redis
        self._stream = stream
        self._grupo = grupo
        self._consumidor = consumidor

    async def preparar(self) -> None:
        """Cria o grupo de consumidores (idempotente)."""
        try:
            await self._redis.xgroup_create(self._stream, self._grupo, id="0", mkstream=True)
        except ResponseError as erro:
            if "BUSYGROUP" not in str(erro):
                raise
            logger.debug("grupo de consumidores ja existe", extra={"grupo": self._grupo})

    async def consumir(
        self, *, limite: int = 10, espera_segundos: float = 1.0
    ) -> list[JobProcessamento]:
        """Le jobs novos do stream (bloqueante ate `espera_segundos`)."""
        entradas = cast(
            list[tuple[str, list[tuple[str, dict[str, str]]]]],
            await self._redis.xreadgroup(
                groupname=self._grupo,
                consumername=self._consumidor,
                count=limite,
                block=int(espera_segundos * 1000),
                streams={self._stream: ">"},
            ),
        )
        return [self._converter(entrada) for stream in entradas for entrada in stream[1]]

    async def confirmar(self, job: JobProcessamento) -> None:
        """Confirma (ack) o job processado."""
        if job.id_mensagem is None:
            return
        await self._redis.xack(self._stream, self._grupo, job.id_mensagem)

    def _converter(self, entrada: tuple[str, dict[str, str]]) -> JobProcessamento:
        """Converte uma entrada do stream em job de processamento."""
        id_mensagem, campos = entrada
        tipos = campos.get("tipos_arquivo", "")
        return JobProcessamento(
            cnpj=campos["cnpj"],
            competencia=campos.get("competencia", ""),
            idempotency_key=campos.get("idempotency_key", ""),
            trace_id=campos.get("trace_id", id_mensagem),
            tipos_arquivo=tuple(item for item in tipos.split(",") if item),
            id_mensagem=id_mensagem,
        )
