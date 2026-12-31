"""Conversao entre o dominio e os contratos compartilhados (Pydantic).

Fronteira onde os dois mundos se encontram. O mapeamento fica na camada
de interfaces, para que nem o dominio nem a aplicacao dependam do
contrato de transporte.
"""

from __future__ import annotations

from decimal import Decimal

from contracts.common.tipos import Competencia as CompetenciaContrato
from contracts.common.tipos import Money, Percentual
from contracts.credito.ciap import (
    ApuracaoCreditoResponse,
    ParcelaCiapResponse,
    SaldoCiapResponse,
)
from pydantic import BaseModel, ConfigDict, Field

from application.dto.apuracao_dto import ApurarCiapResultado
from application.ports.credito import ParcelaApurada
from domain.entities.saldo_ciap import SaldoCiap
from domain.value_objects.competencia import Competencia


def _competencia(valor: Competencia) -> CompetenciaContrato:
    """Converte o VO de competencia no contrato."""
    return CompetenciaContrato(ano=valor.ano, mes=valor.mes)


def competencia_contrato(valor: Competencia) -> CompetenciaContrato:
    """Converte o VO de competencia no contrato (uso publico nas rotas)."""
    return _competencia(valor)


def _money(valor: Decimal) -> Money:
    """Converte um Decimal em Money do contrato."""
    return Money(valor=valor)


def _percentual(valor: Decimal | None) -> Percentual | None:
    """Converte um Decimal em Percentual do contrato."""
    if valor is None:
        return None
    return Percentual(valor=valor)


def resposta_saldo(saldo: SaldoCiap) -> SaldoCiapResponse:
    """Converte o saldo de dominio no contrato de resposta."""
    return SaldoCiapResponse(
        cnpj=saldo.cnpj,
        competencia=_competencia(saldo.competencia),
        saldo_anterior=_money(saldo.saldo_anterior),
        entradas=_money(saldo.entradas),
        estornos=_money(saldo.estornos),
        perdas=_money(saldo.perdas),
        saldo_final=_money(saldo.saldo_final),
        total_parcelas=saldo.total_parcelas,
        limite_apropriacao=(
            _money(saldo.limite_apropriacao) if saldo.limite_apropriacao is not None else None
        ),
        excedeu_limite=saldo.excedeu_limite,
    )


def resposta_parcela(parcela: ParcelaApurada) -> ParcelaCiapResponse:
    """Converte a parcela de dominio no contrato de resposta."""
    return ParcelaCiapResponse(
        numero=parcela.numero,
        competencia=_competencia(parcela.competencia),
        valor=_money(parcela.valor),
        codigo=parcela.codigo,
    )


def resposta_apuracao(resultado: ApurarCiapResultado) -> ApuracaoCreditoResponse:
    """Converte o resultado da apuracao no contrato de resposta."""
    return ApuracaoCreditoResponse(
        cnpj=resultado.cnpj,
        competencia_inicial=_competencia(resultado.competencia_inicial),
        competencia_final=_competencia(resultado.competencia_final),
        saldo=resposta_saldo(resultado.saldo),
        parcelas=[resposta_parcela(parcela) for parcela in resultado.parcelas],
        indice_participacao_medio=_percentual(resultado.indice_participacao_medio),
        tempo_appropriacao_meses=resultado.tempo_apropriacao_meses,
        avisos=list(resultado.avisos),
    )


class ExtratoCreditoResponse(BaseModel):
    """Extrato de parcelas e saldos de um periodo."""

    model_config = ConfigDict(frozen=True)

    cnpj: str
    de_competencia: CompetenciaContrato
    ate_competencia: CompetenciaContrato
    parcelas: list[ParcelaCiapResponse] = Field(default_factory=list)
    total: Decimal = Field(default=Decimal("0.00"))


__all__ = [
    "ExtratoCreditoResponse",
    "competencia_contrato",
    "resposta_apuracao",
    "resposta_parcela",
    "resposta_saldo",
]
