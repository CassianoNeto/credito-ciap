"""Publicador de progresso no Redis Pub/Sub.

O worker publica o evento; o `analytics-service` assina o canal e repassa ao
dashboard via SSE. O worker **nunca** fala com o browser.
"""

from __future__ import annotations

import logging

from contracts.eventos.processamento import EventoProcessamento, ProgressoEmpresa
from redis.asyncio import Redis

from domain.entities.status_empresa import StatusEmpresa

logger = logging.getLogger(__name__)

CANAL_PADRAO = "ciap:progresso"
TIPO_EVENTO = "processamento.progresso"


class RedisPublicadorProgresso:
    """Publica o progresso do processamento no Pub/Sub do Redis."""

    def __init__(self, redis: Redis, *, canal: str = CANAL_PADRAO) -> None:
        self._redis = redis
        self._canal = canal

    async def publicar(self, status: StatusEmpresa, *, trace_id: str) -> None:
        """Publica o evento de progresso da empresa."""
        evento = EventoProcessamento(
            schema_version=1,
            tipo=TIPO_EVENTO,
            trace_id=trace_id,
            cnpj=status.cnpj,
            idempotency_key=status.idempotency_key or "",
            progresso=ProgressoEmpresa(
                schema_version=1,
                cnpj=status.cnpj,
                competencia=status.competencia,
                etapa=status.etapa,
                status=status.status,
                percentual=status.percentual,
                itens_total=status.itens_total,
                itens_processados=status.itens_processados,
                divergencias=status.divergencias,
                mensagem=status.mensagem,
                erro_texto=status.erro_texto,
                atualizado_em=status.atualizado_em,
                versao=status.versao,
            ),
        )
        await self._redis.publish(self._canal, evento.model_dump_json())
        logger.debug(
            "progresso publicado",
            extra={"cnpj": status.cnpj, "etapa": status.etapa.value, "versao": status.versao},
        )
