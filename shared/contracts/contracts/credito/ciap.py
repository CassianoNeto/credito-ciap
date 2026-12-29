"""Contratos do credit-service: apuracao do credito de ICMS sobre imobilizado."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from contracts.common.tipos import Competencia, Money, Percentual


class ParcelaCiapResponse(BaseModel):
    """Parcela de apropriacao do credito (1 a 48)."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    numero: int = Field(ge=1, le=48)
    competencia: Competencia
    valor: Money
    codigo: str | None = None


class SaldoCiapResponse(BaseModel):
    """Saldo de credito de uma empresa em uma competencia."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    cnpj: str
    competencia: Competencia
    saldo_anterior: Money
    entradas: Money
    estornos: Money
    perdas: Money
    saldo_final: Money
    total_parcelas: int = Field(ge=0)
    limite_apropriacao: Money | None = Field(
        default=None, description="Limite do regime, quando aplicavel"
    )
    excedeu_limite: bool = Field(default=False)


class ApuracaoCreditoResponse(BaseModel):
    """Apuracao completa do credito para um periodo."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    cnpj: str
    competencia_inicial: Competencia
    competencia_final: Competencia
    saldo: SaldoCiapResponse
    parcelas: list[ParcelaCiapResponse] = Field(default_factory=list)
    indice_participacao_medio: Percentual | None = None
    tempo_appropriacao_meses: int = Field(
        default=48, description="48 no Real; limitado no Presumido"
    )
    avisos: list[str] = Field(default_factory=list)


class DivergenciaConciliacaoResponse(BaseModel):
    """Divergencia entre o saldo declarado no SPED e o apurado pelo sistema."""

    model_config = ConfigDict(frozen=True)

    cnpj: str
    competencia: Competencia
    saldo_declarado: Money
    saldo_calculado: Money
    diferenca: Money
    tolerancia: Money
    within_tolerancia: bool
