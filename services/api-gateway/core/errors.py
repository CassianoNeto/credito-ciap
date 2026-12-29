"""Traducao de erros de dominio e de infra para respostas HTTP.

Regra do projeto: o handler global registra o detalhe e devolve um codigo
estavel (`ErroResponse`). **Nunca** expoe traceback ou mensagem interna.
"""

from __future__ import annotations

import logging

from contracts.common.erros import ErroResponse
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from domain.exceptions.autorizacao import (
    DestinoIndisponivel,
    DestinoTimeout,
    ErroDominio,
    PermissaoNegada,
    TokenInvalido,
)

logger = logging.getLogger(__name__)

_STATUS_POR_CODIGO: dict[str, int] = {
    TokenInvalido.codigo: status.HTTP_401_UNAUTHORIZED,
    PermissaoNegada.codigo: status.HTTP_403_FORBIDDEN,
    DestinoIndisponivel.codigo: status.HTTP_502_BAD_GATEWAY,
    DestinoTimeout.codigo: status.HTTP_504_GATEWAY_TIMEOUT,
}


def registrar_handlers(app: FastAPI) -> None:
    """Registra os handlers globais de excecao no app FastAPI."""

    @app.exception_handler(ErroDominio)
    async def _handler_erro_dominio(request: Request, exc: ErroDominio) -> JSONResponse:
        """Erros de regra de negocio: status derivado do codigo estavel."""
        codigo_status = _STATUS_POR_CODIGO.get(exc.codigo, status.HTTP_400_BAD_REQUEST)
        cabecalhos = {"WWW-Authenticate": "Bearer"} if exc.codigo == TokenInvalido.codigo else None
        logger.warning(
            "erro de dominio",
            extra={
                "codigo": exc.codigo,
                "detalhe": exc.mensagem,
                "trace_id": request.headers.get("x-trace-id"),
            },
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
