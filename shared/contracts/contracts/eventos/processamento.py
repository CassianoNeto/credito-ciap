"""Contrato de progresso de processamento (SSE) e eventos de fila.

Este e o unico contrato consumido pelo front atraves de Server-Sent Events.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class EtapaProcessamento(StrEnum):
    """Etapas do processamento de uma empresa. A transicao e um state machine no dominio."""

    NA_FILA = "NA_FILA"
    LENDO_SPED = "LENDO_SPED"
    PARSEANDO_SPED = "PARSEANDO_SPED"
    LENDO_XML = "LENDO_XML"
    CRUZANDO_XML = "CRUZANDO_XML"
    CALCULANDO_CIAP = "CALCULANDO_CIAP"
    CONCLUIDA = "CONCLUIDA"
    COM_ALERTA = "COM_ALERTA"
    ERRO = "ERRO"


class StatusProcessamento(StrEnum):
    """Situacao agregada do processamento de uma empresa."""

    PENDENTE = "PENDENTE"
    EM_PROCESSAMENTO = "EM_PROCESSAMENTO"
    CONCLUIDO = "CONCLUIDO"
    COM_ALERTA = "COM_ALERTA"
    ERRO = "ERRO"


class ProgressoEmpresa(BaseModel):
    """Payload do evento SSE `progresso`.

    `versao` e monotonica por CNPJ: o cliente descarta eventos com versao inferior
    a ultima recebida, o que resolve eventos fora de ordem na entrega.
    """

    model_config = ConfigDict(frozen=True)

    schema_version: int = Field(default=1, description="Versao do payload do evento")
    cnpj: str
    competencia: str | None = Field(
        default=None, description="Competencia 'AAAA-MM' em processamento"
    )
    etapa: EtapaProcessamento
    status: StatusProcessamento
    percentual: Decimal = Field(ge=Decimal("0"), le=Decimal("100"))
    itens_total: int | None = None
    itens_processados: int | None = None
    divergencias: int | None = None
    mensagem: str | None = None
    erro_texto: str | None = None
    atualizado_em: datetime
    versao: int = Field(ge=0)


class ResumoProcessamento(BaseModel):
    """Contadores agregados do processamento, para o cabecalho do dashboard."""

    model_config = ConfigDict(frozen=True)

    total_empresas: int = Field(ge=0)
    pendentes: int = Field(ge=0)
    em_processamento: int = Field(ge=0)
    concluidas: int = Field(ge=0)
    com_alerta: int = Field(ge=0)
    com_erro: int = Field(ge=0)
    percentual_concluido: Decimal = Field(ge=Decimal("0"), le=Decimal("100"))
    atualizado_em: datetime


class EventoProcessamento(BaseModel):
    """Evento publicado na fila e no Redis Pub/Sub pelo processing-worker."""

    model_config = ConfigDict(frozen=True)

    schema_version: int = Field(default=1)
    tipo: str = Field(description="Nome do evento, ex.: 'processamento.etapa_concluida'")
    trace_id: str
    cnpj: str
    idempotency_key: str
    progresso: ProgressoEmpresa
