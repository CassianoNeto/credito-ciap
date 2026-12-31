"""Rotas HTTP do credit-service.

Camada de traducao: HTTP <-> caso de uso. **Nenhuma regra de negocio
aqui.** O rateio 1/48, o estorno e o limite do Presumido sao decididos no
dominio.
"""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Annotated

from contracts.common.tipos import RegimeTributario, Uf
from contracts.credito.ciap import ApuracaoCreditoResponse, ParcelaCiapResponse, SaldoCiapResponse
from fastapi import APIRouter, Query, status

from application.dto.apuracao_dto import ApurarCiapComando
from domain.exceptions.credito import SaldoNaoApurado
from domain.value_objects.competencia import Competencia
from interfaces.http.dependencies import ApurarCiapDep, ContainerDep
from interfaces.http.schemas.credito_schema import (
    ExtratoCreditoResponse,
    competencia_contrato,
    resposta_apuracao,
    resposta_parcela,
    resposta_saldo,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/credito", tags=["credito"])

_PADRAO_COMPETENCIA = r"^\d{4}-(0[1-9]|1[0-2])$"

CompetenciaQuery = Annotated[str, Query(pattern=_PADRAO_COMPETENCIA)]


@router.post(
    "/{cnpj}/apurar",
    response_model=ApuracaoCreditoResponse,
    status_code=status.HTTP_200_OK,
)
async def apurar_credito(
    cnpj: str,
    caso_de_uso: ApurarCiapDep,
    competencia: CompetenciaQuery,
    uf: Annotated[Uf, Query(description="UF da empresa, para o limite de apropriacao")],
    regime: Annotated[
        RegimeTributario,
        Query(description="Regime tributario: REAL nao tem limite, PRESUMIDO tem"),
    ],
) -> ApuracaoCreditoResponse:
    """Apura o credito de ICMS sobre imobilizado da competencia.

    Rota interna: invocada pelo `processing-worker` via HTTP depois do
    cruzamento SPED x XML.
    """
    resultado = await caso_de_uso.execute(
        ApurarCiapComando(
            cnpj=cnpj,
            competencia=Competencia.de_texto(competencia),
            uf=uf.value,
            regime=regime,
        )
    )
    logger.info(
        "apuracao de credito concluida",
        extra={
            "cnpj": cnpj,
            "competencia": competencia,
            "saldo_final": str(resultado.saldo.saldo_final),
            "parcelas": len(resultado.parcelas),
        },
    )
    return resposta_apuracao(resultado)


@router.get("/{cnpj}/saldo", response_model=SaldoCiapResponse)
async def obter_saldo(
    cnpj: str,
    container: ContainerDep,
    competencia: CompetenciaQuery,
) -> SaldoCiapResponse:
    """Saldo de credito apurado na competencia."""
    saldo = await container.repositorio_apuracao.obter_saldo(
        cnpj=cnpj,
        competencia=Competencia.de_texto(competencia),
    )
    if saldo is None:
        raise SaldoNaoApurado(cnpj=cnpj, competencia=competencia)
    return resposta_saldo(saldo)


@router.get("/{cnpj}/parcelas", response_model=list[ParcelaCiapResponse])
async def listar_parcelas(
    cnpj: str,
    container: ContainerDep,
    competencia: CompetenciaQuery,
) -> list[ParcelaCiapResponse]:
    """Parcelas de credito apropriadas na competencia."""
    parcelas = await container.repositorio_apuracao.listar_parcelas(
        cnpj=cnpj,
        de=Competencia.de_texto(competencia),
        ate=Competencia.de_texto(competencia),
    )
    return [resposta_parcela(parcela) for parcela in parcelas]


@router.get("/{cnpj}/extrato", response_model=ExtratoCreditoResponse)
async def obter_extrato(
    cnpj: str,
    container: ContainerDep,
    de_competencia: CompetenciaQuery,
    ate_competencia: CompetenciaQuery,
) -> ExtratoCreditoResponse:
    """Extrato de parcelas e saldo total do periodo."""
    de = Competencia.de_texto(de_competencia)
    ate = Competencia.de_texto(ate_competencia)
    parcelas = await container.repositorio_apuracao.listar_parcelas(cnpj=cnpj, de=de, ate=ate)
    total = sum((parcela.valor for parcela in parcelas), start=Decimal("0.00"))

    return ExtratoCreditoResponse(
        cnpj=cnpj,
        de_competencia=competencia_contrato(de),
        ate_competencia=competencia_contrato(ate),
        parcelas=[resposta_parcela(parcela) for parcela in parcelas],
        total=total,
    )


__all__ = ["router"]
