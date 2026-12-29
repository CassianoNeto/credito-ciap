"""Consumer da fila de processamento.

Consome jobs do Redis Streams e dispara o caso de uso. Um job so e confirmado
(`XACK`) apos o processamento concluido: enquanto isso, ele fica **pendente**
e pode ser retomado — o que da retry com backoff e evita job perdido.
"""

from __future__ import annotations

import asyncio
import logging

from application.dto.processamento_dto import JobProcessamento
from application.ports.fila_trabalho import FilaTrabalho
from application.use_cases.processar_empresa import ProcessarEmpresaUseCase
from domain.exceptions.processamento import LockNaoAdquirido

logger = logging.getLogger(__name__)


class ConsumerProcessamento:
    """Loop de consumo da fila de processamento."""

    def __init__(
        self,
        fila: FilaTrabalho,
        caso_de_uso: ProcessarEmpresaUseCase,
        *,
        concorrencia: int = 8,
        tentativas_maximas: int = 3,
        espera_segundos: float = 1.0,
    ) -> None:
        self._fila = fila
        self._caso_de_uso = caso_de_uso
        self._concorrencia = concorrencia
        self._tentativas_maximas = tentativas_maximas
        self._espera = espera_segundos
        self._tentativas: dict[str, int] = {}

    async def executar(self) -> None:
        """Consome jobs indefinidamente."""
        preparar = getattr(self._fila, "preparar", None)
        if preparar is not None:
            await preparar()

        while True:
            jobs = await self._fila.consumir(
                limite=self._concorrencia, espera_segundos=self._espera
            )
            if not jobs:
                continue
            await asyncio.gather(*(self._processar(job) for job in jobs))

    async def _processar(self, job: JobProcessamento) -> None:
        """Processa um job e confirma o sucesso."""
        try:
            await self._caso_de_uso.execute(job)
        except LockNaoAdquirido:
            logger.info(
                "empresa ja em processamento por outro worker",
                extra={"cnpj": job.cnpj},
            )
            await self._aguardar(job)
            return
        except Exception:
            logger.exception(
                "falha ao processar o job",
                extra={"cnpj": job.cnpj, "competencia": job.competencia},
            )
            await self._aguardar(job)
            return

        self._tentativas.pop(job.idempotency_key, None)
        await self._fila.confirmar(job)

    async def _aguardar(self, job: JobProcessamento) -> None:
        """Espera antes de tentar de novo; descarta apos N tentativas.

        O job permanece pendente no stream: ele nao e perdido, apenas nao e
        confirmado.
        """
        tentativas = self._tentativas.get(job.idempotency_key, 0) + 1
        self._tentativas[job.idempotency_key] = tentativas

        if tentativas >= self._tentativas_maximas:
            logger.error(
                "job esgotou as tentativas, descartado",
                extra={"cnpj": job.cnpj, "competencia": job.competencia},
            )
            self._tentativas.pop(job.idempotency_key, None)
            await self._fila.confirmar(job)
            return

        await asyncio.sleep(self._espera * tentativas)
