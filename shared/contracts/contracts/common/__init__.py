"""Tipos base, paginacao e envelope de erro compartilhados."""

from contracts.common.erros import DetalheErro, ErroResponse
from contracts.common.paginacao import PaginaRequest, PaginaResponse
from contracts.common.tipos import (
    CEM_CENTAVOS,
    TOLERANCIA_CONCILIACAO,
    ChaveNfe,
    ChaveNfeTexto,
    Cnpj,
    CnpjTexto,
    Competencia,
    Money,
    Percentual,
    PeriodoCompetencia,
    RegimeTributario,
    Uf,
)

__all__ = [
    "CEM_CENTAVOS",
    "TOLERANCIA_CONCILIACAO",
    "ChaveNfe",
    "ChaveNfeTexto",
    "Cnpj",
    "CnpjTexto",
    "Competencia",
    "DetalheErro",
    "ErroResponse",
    "Money",
    "PaginaRequest",
    "PaginaResponse",
    "Percentual",
    "PeriodoCompetencia",
    "RegimeTributario",
    "Uf",
]
