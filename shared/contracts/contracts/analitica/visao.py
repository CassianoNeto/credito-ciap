"""Contratos de analise: visao gerencial e drill-down operacional."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from contracts.common.tipos import Money, RegimeTributario, Uf


class IndicadorGerencial(BaseModel):
    """Card do dashboard gerencial."""

    model_config = ConfigDict(frozen=True)

    rotulo: str
    valor: Decimal
    formatacao: str = Field(description="'moeda', 'percentual' ou 'numero'")
    variacao_periodo_anterior: Decimal | None = None
    quantidade_empresas: int | None = None


class VisaoGeralResponse(BaseModel):
    """Visao gerencial consolidada da carteira."""

    model_config = ConfigDict(frozen=True)

    saldo_credito_total: Money
    total_divergencias: int
    empresas_com_alerta: int
    empresas_processadas: int
    empresas_total: int
    cobertura_percentual: Decimal = Field(ge=Decimal("0"), le=Decimal("100"))
    por_regime: dict[RegimeTributario, Decimal] = Field(default_factory=dict)
    por_uf: dict[Uf, Decimal] = Field(default_factory=dict)
    atualizado_em: date


class SerieTemporalResponse(BaseModel):
    """Serie temporal para os graficos do dashboard (saldo de credito por competencia)."""

    model_config = ConfigDict(frozen=True)

    pontos: list[tuple[str, Decimal]] = Field(description="Lista de (competencia, valor)")
    granularity: str = Field(default="MENSAL", description="'MENSAL' ou 'TRIMESTRAL'")
