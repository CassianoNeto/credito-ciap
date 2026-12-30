"""Traducao de erros de dominio para respostas HTTP.

Regra do projeto: o handler global registra o detalhe e devolve um codigo
estavel. **Nunca** expoe traceback ou mensagem interna de banco.
"""

from __future__ import annotations

import logging

from contracts.common.erros import ErroResponse
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from domain.exceptions.ingestao import (
    ArquivoMuitoGrande,
    ArquivoNaoEncontrado,
    CnpjForaDoEscopo,
    DestinoIndisponivel,
    EmpresaNaoCadastrada,
    ErroDominio,
    FormatoArquivoInvalido,
    LoteNaoEncontrado,
    RateLimitExcedido,
    TransicaoDeStatusInvalida,
)
from domain.value_objects.cnpj import CnpjInvalido as CnpjInvalidoDominio

logger = logging.getLogger(__name__)


_STATUS_POR_CODIGO: dict[str, int] = {
    CnpjInvalidoDominio.codigo: status.HTTP_422_UNPROCESSABLE_ENTITY,
    ArquivoMuitoGrande.codigo: status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
    CnpjForaDoEscopo.codigo: status.HTTP_403_FORBIDDEN,
    DestinoIndisponivel.codigo: status.HTTP_502_BAD_GATEWAY,
    RateLimitExcedido.codigo: status.HTTP_429_TOO_MANY_REQUESTS,
    FormatoArquivoInvalido.codigo: status.HTTP_422_UNPROCESSABLE_ENTITY,
    EmpresaNaoCadastrada.codigo: status.HTTP_422_UNPROCESSABLE_ENTITY,
    TransicaoDeStatusInvalida.codigo: status.HTTP_409_CONFLICT,
    ArquivoNaoEncontrado.codigo: status.HTTP_404_NOT_FOUND,
    LoteNaoEncontrado.codigo: status.HTTP_404_NOT_FOUND,
}


def registrar_handlers(app: FastAPI) -> None:
    """Registra os handlers globais de excecao no app FastAPI."""

    @app.exception_handler(ErroDominio)
    async def _handler_erro_dominio(_request: Request, exc: ErroDominio) -> JSONResponse:
        codigo_status = _STATUS_POR_CODIGO.get(exc.codigo, status.HTTP_400_BAD_REQUEST)
        logger.warning(
            "erro de dominio",
            extra={"codigo": exc.codigo, "detalhe": exc.mensagem},
        )
        return JSONResponse(
            status_code=codigo_status,
            content=ErroResponse(codigo=exc.codigo, mensagem=exc.mensagem).model_dump(),
        )

    @app.exception_handler(SQLAlchemyError)
    async def _handler_erro_banco(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.exception("erro de banco de dados", extra={"detalhe": str(exc)})
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErroResponse(
                codigo="ERRO_INTERNO",
                mensagem="Erro interno ao acessar os dados. Tente novamente em instantes.",
            ).model_dump(),
        )
