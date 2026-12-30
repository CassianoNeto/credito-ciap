"""Fakes das ports do worker (em memoria, sem Redis nem disco)."""

from __future__ import annotations

from datetime import UTC, datetime

from contracts.eventos.processamento import EtapaProcessamento

from application.dto.processamento_dto import JobProcessamento, ModoJob, ResultadoEtapa
from domain.entities.status_empresa import StatusEmpresa

CNPJ_EXEMPLO = "12345678000195"


class RelogioFixo:
    """Relogio que sempre devolve o mesmo instante."""

    def __init__(self, instante: datetime | None = None) -> None:
        self.instante = instante or datetime(2026, 12, 29, 12, 0, tzinfo=UTC)

    def agora(self) -> datetime:
        """Devolve o instante fixo."""
        return self.instante


class LockFalso:
    """Lock em memoria: informa se o CNPJ esta livre."""

    def __init__(self, ocupado: bool = False) -> None:
        self._ocupado = ocupado
        self.adquiridos: list[str] = []
        self.liberados: list[str] = []

    async def adquirir(self, cnpj: str) -> bool:
        """Simula a aquisicao do lock."""
        if self._ocupado:
            return False
        self.adquiridos.append(cnpj)
        return True

    async def renovar(self, cnpj: str) -> bool:
        """Simula a renovacao do lock."""
        return True

    async def liberar(self, cnpj: str) -> None:
        """Simula a liberacao do lock."""
        self.liberados.append(cnpj)


class RepositorioStatusEmMemoria:
    """Repositorio de status em memoria, por CNPJ."""

    def __init__(self) -> None:
        self.statuses: dict[str, StatusEmpresa] = {}

    async def obter(self, cnpj: str) -> StatusEmpresa | None:
        """Devolve o status guardado, se existir."""
        return self.statuses.get(cnpj)

    async def salvar(self, status: StatusEmpresa) -> None:
        """Guarda o status."""
        self.statuses[status.cnpj] = status


class PublicadorFalso:
    """Publicador em memoria: registra o que foi publicado."""

    def __init__(self) -> None:
        self.publicados: list[StatusEmpresa] = []

    async def publicar(self, status: StatusEmpresa, *, trace_id: str) -> None:
        """Registra a publicacao."""
        self.publicados.append(status)


class ExecutorFalso:
    """Executor em memoria: devolve um resultado predefinido por etapa."""

    def __init__(
        self,
        resultado: ResultadoEtapa | None = None,
        resultado_por_etapa: dict[EtapaProcessamento, ResultadoEtapa] | None = None,
    ) -> None:
        self.resultado = resultado or ResultadoEtapa()
        self.resultado_por_etapa = resultado_por_etapa or {}
        self.executadas: list[EtapaProcessamento] = []

    async def executar(self, etapa: EtapaProcessamento, job: JobProcessamento) -> ResultadoEtapa:
        """Registra a execucao e devolve o resultado da etapa."""
        self.executadas.append(etapa)
        return self.resultado_por_etapa.get(etapa, self.resultado)


def job_de_exemplo(
    *,
    tipo: str = "XML_ENTRADA",
    modo: ModoJob = ModoJob.LOTE,
    storage_keys: tuple[str, ...] = (
        "ciap-12345678000195/2026-12/XML_ENTRADA/abc.xml",
        "ciap-12345678000195/2026-12/XML_ENTRADA/def.xml",
    ),
) -> JobProcessamento:
    """Monta um job de processamento.

    Por padrao: XML em LOTE (ciclo LENDO_XML -> CRUZANDO_XML -> CALCULANDO_CIAP),
    que cobre os testes de divergencias em CRUZANDO_XML.
    """
    return JobProcessamento(
        job_id="job-1",
        cnpj=CNPJ_EXEMPLO,
        competencia="2026-12",
        tipo=tipo,
        modo=modo,
        idempotency_key="12345678000195|2026-12|XML_ENTRADA|abc123",
        trace_id="trace-1",
        storage_keys=storage_keys,
    )
