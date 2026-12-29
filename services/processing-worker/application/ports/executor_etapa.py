"""Port de execucao de uma etapa do processamento.

Cada etapa (ler SPED, parsear, cruzar XML, apurar CIAP) e executada por um
**adaptador** que orquestra os servicos de dominio correspondentes.
"""

from __future__ import annotations

from typing import Protocol

from contracts.eventos.processamento import EtapaProcessamento

from application.dto.processamento_dto import JobProcessamento, ResultadoEtapa


class ExecutorEtapa(Protocol):
    """Executa uma etapa do processamento de uma empresa."""

    async def executar(self, etapa: EtapaProcessamento, job: JobProcessamento) -> ResultadoEtapa:
        """Executa a etapa e devolve o resultado."""
        ...
