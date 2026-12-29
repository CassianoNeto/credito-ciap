"""Caso de uso: processar o job de uma empresa.

Orquestra o ciclo de vida do processamento de **uma** empresa:

1. adquire o lock por CNPJ (um worker por empresa);
2. carrega (ou cria) o status persistido;
3. avanca as etapas, persistindo e publicando o progresso a cada transicao;
4. conclui com o total de divergencias (que define `CONCLUIDA` vs `COM_ALERTA`);
5. libera o lock — inclusive quando a etapa falha.

Uma empresa quebrada **nao** derruba as outras: a excecao sobe para o
consumer, que registra o erro e devolve o job para a fila.
"""

from __future__ import annotations

import logging

from application.dto.processamento_dto import JobProcessamento
from application.ports.executor_etapa import ExecutorEtapa
from application.ports.lock_cnpj import LockCnpj
from application.ports.publicador_progresso import PublicadorProgresso
from application.ports.relogio import Relogio
from application.ports.repositorio_status_empresa import RepositorioStatusEmpresa
from domain.entities.status_empresa import StatusEmpresa
from domain.exceptions.processamento import LockNaoAdquirido
from domain.services.maquina_estados import etapas_do_ciclo

logger = logging.getLogger(__name__)


class ProcessarEmpresaUseCase:
    """Processa o job de uma empresa, com lock exclusivo por CNPJ."""

    def __init__(
        self,
        lock: LockCnpj,
        repositorio: RepositorioStatusEmpresa,
        publicador: PublicadorProgresso,
        executor: ExecutorEtapa,
        relogio: Relogio,
    ) -> None:
        self._lock = lock
        self._repositorio = repositorio
        self._publicador = publicador
        self._executor = executor
        self._relogio = relogio

    async def execute(self, job: JobProcessamento) -> StatusEmpresa:
        """Processa o job e devolve o status final da empresa."""
        if not await self._lock.adquirir(job.cnpj):
            raise LockNaoAdquirido(job.cnpj)

        status = await self._status_inicial(job)
        if self._ja_processado(status, job):
            logger.info(
                "job ja processado, ignorando",
                extra={"cnpj": job.cnpj, "competencia": job.competencia},
            )
            await self._lock.liberar(job.cnpj)
            return status

        try:
            return await self._executar_ciclo(job, status)
        except Exception as exc:
            logger.exception(
                "falha no processamento da empresa",
                extra={"cnpj": job.cnpj, "competencia": job.competencia},
            )
            await self._registrar_erro(job, status, exc)
            raise
        finally:
            await self._lock.liberar(job.cnpj)

    async def _status_inicial(self, job: JobProcessamento) -> StatusEmpresa:
        """Carrega o status persistido ou cria o status de fila."""
        status = await self._repositorio.obter(job.cnpj)
        if status is not None:
            return status
        return StatusEmpresa.na_fila(
            job.cnpj,
            competencia=job.competencia,
            atualizado_em=self._relogio.agora(),
        )

    def _ja_processado(self, status: StatusEmpresa, job: JobProcessamento) -> bool:
        """Informa se o job ja foi processado (idempotencia por chave)."""
        terminal = status.etapa.value in {"CONCLUIDA", "COM_ALERTA", "ERRO"}
        return terminal and status.idempotency_key == job.idempotency_key

    async def _executar_ciclo(self, job: JobProcessamento, status: StatusEmpresa) -> StatusEmpresa:
        """Percorre as etapas do ciclo, publicando o progresso."""
        divergencias = status.divergencias or 0

        for etapa in etapas_do_ciclo(job.tipos_arquivo):
            status = status.avancar(
                etapa,
                atualizado_em=self._relogio.agora(),
                idempotency_key=job.idempotency_key,
            )
            await self._persistir_e_publicar(job, status)

            resultado = await self._executor.executar(etapa, job)
            divergencias += resultado.divergencias
            status = status.atualizar_progresso(
                atualizado_em=self._relogio.agora(),
                itens_total=resultado.itens_total,
                itens_processados=resultado.itens_processados,
                divergencias=divergencias,
                mensagem=resultado.mensagem,
            )
            await self._persistir_e_publicar(job, status)

        status = status.concluir(
            atualizado_em=self._relogio.agora(),
            divergencias=divergencias,
            mensagem="Processamento concluido",
        )
        await self._persistir_e_publicar(job, status)
        return status

    async def _persistir_e_publicar(self, job: JobProcessamento, status: StatusEmpresa) -> None:
        """Persiste o status e publica o progresso (o dashboard ve na hora)."""
        await self._repositorio.salvar(status)
        await self._publicador.publicar(status, trace_id=job.trace_id)

    async def _registrar_erro(
        self, job: JobProcessamento, status: StatusEmpresa, erro: Exception
    ) -> None:
        """Grava o erro no status da empresa e publica."""
        status = status.registrar_erro(
            atualizado_em=self._relogio.agora(),
            erro_texto=str(erro)[:500],
        )
        await self._persistir_e_publicar(job, status)
