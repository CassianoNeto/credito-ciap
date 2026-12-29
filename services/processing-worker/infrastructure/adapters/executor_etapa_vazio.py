"""Executor de etapa sem processador implementado.

Os parsers (SPED Fiscal e XML) e a apuracao do CIAP ainda nao existem. Este
adapter e o **ponto de ligacao** previsto para eles: quando o `sped-service`,
o `xml-service`, o `matching-service` e o `credit-service` tiverem os
endpoints de processamento, o executor passa a orquestrar as chamadas.

Ate la, a etapa e registrada e o ciclo avanca — a maquina de estados, o lock
por CNPJ e a publicacao de progresso ja funcionam de ponta a ponta.
"""

from __future__ import annotations

import logging

from contracts.eventos.processamento import EtapaProcessamento

from application.dto.processamento_dto import JobProcessamento, ResultadoEtapa

logger = logging.getLogger(__name__)


class ExecutorEtapaVazio:
    """Executa a etapa sem processador: registra e devolve resultado vazio."""

    async def executar(self, etapa: EtapaProcessamento, job: JobProcessamento) -> ResultadoEtapa:
        """Registra a etapa e devolve um resultado vazio."""
        logger.info(
            "etapa sem processador implementado",
            extra={
                "cnpj": job.cnpj,
                "competencia": job.competencia,
                "etapa": etapa.value,
            },
        )
        return ResultadoEtapa()
