"""Conversao entre os contratos compartilhados (Pydantic) e os DTOs da aplicacao.

Esta e a unica fronteira onde os dois mundos se encontram. O mapeamento
fica na camada de interfaces, para que nem o dominio nem a aplicacao
dependam do contrato de transporte.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from contracts.sped.processar_response import (
    ErroProcessamento,
    ProcessarArquivoSpedRequest,
    ProcessarArquivoSpedResponse,
)
from pydantic import BaseModel, ConfigDict, Field

from application.dto.sped_dto import (
    BensCnpjResultado,
    ObterBensCnpjComando,
    ParsearArquivoSpedComando,
    ParsearArquivoSpedResultado,
)
from application.ports.repositorio import BuscadorBytesArquivo
from domain.value_objects.chave_nfe import CNPJ

# ---------- processamento ----------


async def comando_parsear(
    request: ProcessarArquivoSpedRequest,
    buscador: BuscadorBytesArquivo,
) -> ParsearArquivoSpedComando:
    """Monta o comando de aplicacao: baixa os bytes do storage e empacota o caso de uso.

    O `storage_key` vem do body. Os bytes sao baixados pela port
    `BuscadorBytesArquivo` injetada no router - assim o caso de uso
    continua puro (sem I/O de rede).
    """
    CNPJ(request.cnpj)  # dispara CNPJInvalido cedo - traduzido em 422
    bytes_ = await buscador.obter(request.cnpj, request.storage_key)
    return ParsearArquivoSpedComando(
        cnpj=request.cnpj,
        competencia=request.competencia,
        arquivo_bytes=[bytes_],
        trace_id=request.trace_id,
    )


def resposta_processar(
    arquivo_id: str, resultado: ParsearArquivoSpedResultado
) -> ProcessarArquivoSpedResponse:
    """Converte o DTO de saida do caso de uso no contrato de resposta."""
    return ProcessarArquivoSpedResponse(
        arquivo_id=arquivo_id,
        cnpj=resultado.cnpj,
        competencia=resultado.competencia,
        versao_final=resultado.versao_final,
        itens_total=resultado.itens_total,
        itens_processados=resultado.itens_processados,
        erros=[ErroProcessamento(**vars(e)) for e in resultado.erros],
        mensagem=resultado.mensagem,
    )


# ---------- consulta de bens ----------


def consulta_bens(cnpj: str, competencia: str) -> ObterBensCnpjComando:
    """Monta o comando de consulta a partir dos parametros da rota."""
    CNPJ(cnpj)  # dispara CNPJInvalido cedo - 422
    return ObterBensCnpjComando(cnpj=cnpj, competencia=competencia)


# ---------- schemas de resposta de bens ----------


class BemCadastroResponse(BaseModel):
    """Resposta HTTP para um bem cadastrado (Bloco 0300)."""

    model_config = ConfigDict(frozen=True)

    cod_ind_bem: str
    descr_item: str
    tip_item: str
    ncm: str | None
    vl_item: Decimal = Field(description="Valor do bem preservado em Decimal")


class BemMovimentoResponse(BaseModel):
    """Resposta HTTP para uma movimentacao (Bloco G125)."""

    model_config = ConfigDict(frozen=True)

    cod_ind_bem: str
    tipo_mov: str
    dt_mov: date
    vl_imob_icms_op: Decimal


class CiapSaldoResponse(BaseModel):
    """Resposta HTTP para o saldo CIAP (Bloco G110)."""

    model_config = ConfigDict(frozen=True)

    competencia: str
    vl_bc_tot: Decimal
    vl_icms: Decimal
    cod_pis: str
    cod_cofins: str


class BensCnpjResponse(BaseModel):
    """Resposta HTTP da consulta de bens por CNPJ/competencia."""

    model_config = ConfigDict(frozen=True)

    cnpj: str
    competencia: str
    bens_cadastro: tuple[BemCadastroResponse, ...]
    movimentos: tuple[BemMovimentoResponse, ...]
    saldos_ciap: tuple[CiapSaldoResponse, ...]


def resposta_bens(resultado: BensCnpjResultado) -> BensCnpjResponse:
    """Converte o DTO da aplicacao no schema de resposta HTTP."""
    return BensCnpjResponse(
        cnpj=resultado.cnpj,
        competencia=resultado.competencia,
        bens_cadastro=tuple(
            BemCadastroResponse(
                cod_ind_bem=b.cod_ind_bem,
                descr_item=b.descr_item,
                tip_item=b.tip_item,
                ncm=b.ncm,
                vl_item=Decimal(b.vl_item),
            )
            for b in resultado.bens_cadastro
        ),
        movimentos=tuple(
            BemMovimentoResponse(
                cod_ind_bem=m.cod_ind_bem,
                tipo_mov=m.tipo_mov,
                dt_mov=m.dt_mov,
                vl_imob_icms_op=Decimal(m.vl_imob_icms_op),
            )
            for m in resultado.movimentos
        ),
        saldos_ciap=tuple(
            CiapSaldoResponse(
                competencia=s.competencia,
                vl_bc_tot=Decimal(s.vl_bc_tot),
                vl_icms=Decimal(s.vl_icms),
                cod_pis=s.cod_pis,
                cod_cofins=s.cod_cofins,
            )
            for s in resultado.saldos_ciap
        ),
    )


__all__ = [
    "BemCadastroResponse",
    "BemMovimentoResponse",
    "BensCnpjResponse",
    "CiapSaldoResponse",
    "comando_parsear",
    "consulta_bens",
    "resposta_bens",
    "resposta_processar",
]
