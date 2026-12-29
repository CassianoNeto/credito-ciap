"""Traducao de erros de dominio e de infra para respostas HTTP.

O handler global registra o detalhe e devolve um codigo estavel. **Nunca**
expoe traceback nem mensagem interna de banco.
"""

from __future__ import annotations

import logging

from contracts.common.erros import ErroResponse
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from domain.exceptions.autenticacao import (
    CredenciaisInvalidas,
    CredencialIncompleta,
    ErroDominio,
    TokenInvalido,
)

logger = logging.getLogger(__name__)

_STATUS_POR_CODIGO: dict[str, int] = {
    CredenciaisInvalidas.codigo: status.HTTP_401_UNAUTHORIZED,
    TokenInvalido.codigo: status.HTTP_401_UNAUTHORIZED,
    # 422 (Unprocessable Content) escrito como literal: o nome do status varies
    # entre versoes do FastAPI.
    CredencialIncompleta.codigo: 422,
}


def registrar_handlers(app: FastAPI) -> None:
    """Registra os handlers globais de excecao no app FastAPI."""

    @app.exception_handler(ErroDominio)
    async def _handler_erro_dominio(request: Request, exc: ErroDominio) -> JSONResponse:
        """Erros de regra de negocio: status derivado do codigo estavel."""
        codigo_status = _STATUS_POR_CODIGO.get(exc.codigo, status.HTTP_400_BAD_REQUEST)
        cabecalhos = (
            {"WWW-Authenticate": "Bearer"}
            if codigo_status == status.HTTP_401_UNAUTHORIZED
            else None
        )
        logger.warning(
            "erro de dominio",
            extra={"codigo": exc.codigo, "detalhe": exc.mensagem},
        )
        return JSONResponse(
            status_code=codigo_status,
            headers=cabecalhos,
            content=ErroResponse(
                codigo=exc.codigo,
                mensagem=exc.mensagem,
                trace_id=request.headers.get("x-trace-id"),
            ).model_dump(),
        )

    @app.exception_handler(SQLAlchemyError)
    async def _handler_erro_banco(_request: Request, exc: SQLAlchemyError) -> JSONResponse:
        """Erro de banco: loga o detalhe e devolve mensagem generica."""
        logger.exception("erro de banco de dados", extra={"detalhe": str(exc)})
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErroResponse(
                codigo="ERRO_INTERNO",
                mensagem="Erro interno ao acessar os dados. Tente novamente em instantes.",
            ).model_dump(),
        )
