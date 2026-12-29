"""Entidade de dominio: status do processamento de uma empresa.

Entidade **imutavel**: cada avanco de etapa devolve uma nova instancia. O
campo `versao` e monotonico por CNPJ — e o que permite ao cliente (e ao
`analytics-service`) descartar eventos fora de ordem.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal

from contracts.eventos.processamento import EtapaProcessamento, StatusProcessamento

from domain.services.maquina_estados import exigir_transicao

CENTO = Decimal("100")

PERCENTUAL_POR_ETAPA: dict[EtapaProcessamento, Decimal] = {
    EtapaProcessamento.NA_FILA: Decimal("0"),
    EtapaProcessamento.LENDO_SPED: Decimal("5"),
    EtapaProcessamento.PARSEANDO_SPED: Decimal("15"),
    EtapaProcessamento.LENDO_XML: Decimal("35"),
    EtapaProcessamento.CRUZANDO_XML: Decimal("65"),
    EtapaProcessamento.CALCULANDO_CIAP: Decimal("90"),
    EtapaProcessamento.CONCLUIDA: CENTO,
    EtapaProcessamento.COM_ALERTA: CENTO,
    EtapaProcessamento.ERRO: Decimal("0"),
}

STATUS_POR_ETAPA: dict[EtapaProcessamento, StatusProcessamento] = {
    EtapaProcessamento.NA_FILA: StatusProcessamento.PENDENTE,
    EtapaProcessamento.LENDO_SPED: StatusProcessamento.EM_PROCESSAMENTO,
    EtapaProcessamento.PARSEANDO_SPED: StatusProcessamento.EM_PROCESSAMENTO,
    EtapaProcessamento.LENDO_XML: StatusProcessamento.EM_PROCESSAMENTO,
    EtapaProcessamento.CRUZANDO_XML: StatusProcessamento.EM_PROCESSAMENTO,
    EtapaProcessamento.CALCULANDO_CIAP: StatusProcessamento.EM_PROCESSAMENTO,
    EtapaProcessamento.CONCLUIDA: StatusProcessamento.CONCLUIDO,
    EtapaProcessamento.COM_ALERTA: StatusProcessamento.COM_ALERTA,
    EtapaProcessamento.ERRO: StatusProcessamento.ERRO,
}


@dataclass(frozen=True, slots=True)
class StatusEmpresa:
    """Estado do processamento de uma empresa, por competencia."""

    cnpj: str
    etapa: EtapaProcessamento
    versao: int
    percentual: Decimal
    atualizado_em: datetime
    competencia: str | None = None
    status: StatusProcessamento = StatusProcessamento.PENDENTE
    idempotency_key: str | None = None
    itens_total: int | None = None
    itens_processados: int | None = None
    divergencias: int | None = None
    mensagem: str | None = None
    erro_texto: str | None = None

    @classmethod
    def na_fila(
        cls, cnpj: str, *, competencia: str | None, atualizado_em: datetime
    ) -> StatusEmpresa:
        """Cria o status inicial de uma empresa que entrou na fila."""
        return cls(
            cnpj=cnpj,
            etapa=EtapaProcessamento.NA_FILA,
            versao=0,
            percentual=PERCENTUAL_POR_ETAPA[EtapaProcessamento.NA_FILA],
            atualizado_em=atualizado_em,
            competencia=competencia,
            status=StatusProcessamento.PENDENTE,
        )

    def avancar(
        self,
        etapa: EtapaProcessamento,
        *,
        atualizado_em: datetime,
        mensagem: str | None = None,
        percentual: Decimal | None = None,
        itens_total: int | None = None,
        itens_processados: int | None = None,
        idempotency_key: str | None = None,
    ) -> StatusEmpresa:
        """Avanca para a proxima etapa, validando a transicao."""
        exigir_transicao(self.etapa, etapa)
        return replace(
            self,
            etapa=etapa,
            status=STATUS_POR_ETAPA[etapa],
            versao=self.versao + 1,
            percentual=percentual if percentual is not None else PERCENTUAL_POR_ETAPA[etapa],
            atualizado_em=atualizado_em,
            mensagem=mensagem if mensagem is not None else self.mensagem,
            itens_total=itens_total if itens_total is not None else self.itens_total,
            itens_processados=(
                itens_processados if itens_processados is not None else self.itens_processados
            ),
            idempotency_key=(
                idempotency_key if idempotency_key is not None else self.idempotency_key
            ),
            erro_texto=None,
        )

    def atualizar_progresso(
        self,
        *,
        atualizado_em: datetime,
        itens_total: int | None = None,
        itens_processados: int | None = None,
        divergencias: int | None = None,
        mensagem: str | None = None,
    ) -> StatusEmpresa:
        """Refina os contadores da etapa corrente (mesma etapa, versao nova)."""
        return replace(
            self,
            versao=self.versao + 1,
            atualizado_em=atualizado_em,
            itens_total=itens_total if itens_total is not None else self.itens_total,
            itens_processados=(
                itens_processados if itens_processados is not None else self.itens_processados
            ),
            divergencias=divergencias if divergencias is not None else self.divergencias,
            mensagem=mensagem if mensagem is not None else self.mensagem,
        )

    def concluir(
        self,
        *,
        atualizado_em: datetime,
        divergencias: int,
        mensagem: str | None = None,
    ) -> StatusEmpresa:
        """Conclui o processamento (com alerta quando ha divergencias)."""
        etapa = EtapaProcessamento.COM_ALERTA if divergencias > 0 else EtapaProcessamento.CONCLUIDA
        return replace(
            self,
            etapa=etapa,
            status=STATUS_POR_ETAPA[etapa],
            versao=self.versao + 1,
            percentual=CENTO,
            atualizado_em=atualizado_em,
            divergencias=divergencias,
            mensagem=mensagem,
            erro_texto=None,
        )

    def registrar_erro(self, *, atualizado_em: datetime, erro_texto: str) -> StatusEmpresa:
        """Registra a falha do processamento desta empresa."""
        return replace(
            self,
            etapa=EtapaProcessamento.ERRO,
            status=StatusProcessamento.ERRO,
            versao=self.versao + 1,
            atualizado_em=atualizado_em,
            mensagem="Falha no processamento",
            erro_texto=erro_texto,
        )
