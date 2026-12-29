"""Testes do caso de uso `ProcessarEmpresaUseCase`."""

from __future__ import annotations

import pytest
from contracts.eventos.processamento import EtapaProcessamento

from application.dto.processamento_dto import ResultadoEtapa
from application.use_cases.processar_empresa import ProcessarEmpresaUseCase
from domain.exceptions.processamento import LockNaoAdquirido
from tests.factories.fakes import (
    CNPJ_EXEMPLO,
    ExecutorFalso,
    LockFalso,
    PublicadorFalso,
    RelogioFixo,
    RepositorioStatusEmMemoria,
    job_de_exemplo,
)


def _montar(
    *,
    lock: LockFalso | None = None,
    executor: ExecutorFalso | None = None,
) -> tuple[ProcessarEmpresaUseCase, RepositorioStatusEmMemoria, PublicadorFalso]:
    """Monta o caso de uso com os fakes em memoria."""
    repositorio = RepositorioStatusEmMemoria()
    publicador = PublicadorFalso()
    caso_de_uso = ProcessarEmpresaUseCase(
        lock=lock or LockFalso(),
        repositorio=repositorio,
        publicador=publicador,
        executor=executor or ExecutorFalso(),
        relogio=RelogioFixo(),
    )
    return caso_de_uso, repositorio, publicador


async def test_deve_concluir_o_processamento_e_persistir_o_status() -> None:
    caso_de_uso, repositorio, publicador = _montar()

    status = await caso_de_uso.execute(job_de_exemplo())

    assert status.etapa is EtapaProcessamento.CONCLUIDA
    assert status.status.value == "CONCLUIDO"
    assert repositorio.statuses[CNPJ_EXEMPLO].etapa is EtapaProcessamento.CONCLUIDA
    assert publicador.publicados, "o progresso deve ser publicado"


async def test_deve_avancar_a_versao_a_cada_transicao() -> None:
    caso_de_uso, _, _ = _montar()

    status = await caso_de_uso.execute(job_de_exemplo())

    assert status.versao > 1


async def test_deve_marcar_com_alerta_quando_ha_divergencias() -> None:
    caso_de_uso, _, _ = _montar(
        executor=ExecutorFalso(
            resultado_por_etapa={
                EtapaProcessamento.CRUZANDO_XML: ResultadoEtapa(divergencias=3),
            },
        ),
    )

    status = await caso_de_uso.execute(job_de_exemplo())

    assert status.etapa is EtapaProcessamento.COM_ALERTA
    assert status.divergencias == 3


async def test_deve_liberar_o_lock_ao_concluir() -> None:
    lock = LockFalso()
    caso_de_uso, _, _ = _montar(lock=lock)

    await caso_de_uso.execute(job_de_exemplo())

    assert lock.liberados == [CNPJ_EXEMPLO]


async def test_deve_recusar_o_processamento_quando_o_lock_esta_ocupado() -> None:
    caso_de_uso, _, publicador = _montar(lock=LockFalso(ocupado=True))

    with pytest.raises(LockNaoAdquirido):
        await caso_de_uso.execute(job_de_exemplo())

    assert publicador.publicados == []


async def test_deve_registrar_o_erro_e_publicar_o_status_com_erro() -> None:
    class ExecutorComFalha(ExecutorFalso):
        """Executor que falha na segunda etapa."""

        async def executar(self, etapa, job):  # type: ignore[no-untyped-def]
            if len(self.executadas) >= 1:
                raise RuntimeError("falha ao ler o arquivo SPED")
            return await super().executar(etapa, job)

    caso_de_uso, repositorio, publicador = _montar(executor=ExecutorComFalha())

    with pytest.raises(RuntimeError):
        await caso_de_uso.execute(job_de_exemplo())

    status = repositorio.statuses[CNPJ_EXEMPLO]
    assert status.etapa is EtapaProcessamento.ERRO
    assert status.erro_texto is not None
    assert publicador.publicados


async def test_deve_ignorar_job_ja_processado() -> None:
    caso_de_uso, repositorio, _ = _montar()
    job = job_de_exemplo()
    await caso_de_uso.execute(job)

    executor = ExecutorFalso()
    caso_de_uso_segunda = ProcessarEmpresaUseCase(
        lock=LockFalso(),
        repositorio=repositorio,
        publicador=PublicadorFalso(),
        executor=executor,
        relogio=RelogioFixo(),
    )

    await caso_de_uso_segunda.execute(job)

    assert executor.executadas == [], "o job ja processado nao deve ser reexecutado"
