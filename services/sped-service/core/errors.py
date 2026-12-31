"""Traducao de erros de dominio e de infra para respostas HTTP.

Regra do projeto: o handler global registra o detalhe e devolve um codigo
estavel. **Nunca** expoe traceback ou mensagem interna de banco.
"""

from __future__ import annotations

import logging

from contracts.common.erros import ErroResponse
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from domain.exceptions.sped import (
    ArquivoSpedNaoEncontrado,
    CNPJInvalido,
    CNPJNaoConfere,
    CompetenciaInvalida,
    ErroDominio,
    SpedFormatoInvalido,
    SpedRegistroDesconhecido,
)

logger = logging.getLogger(__name__)


# Mapeamento de codigo estavel -> status HTTP.
# Erros do parser e de validacao de entrada -> 422 (regra de negocio).
# Arquivo nao encontrado no storage -> 404 (recurso apontado nao existe).
# Usamos o literal inteiro (em vez de `status.HTTP_422_UNPROCESSABLE_*`) para
# evitar deprecation warnings entre versoes do FastAPI (HTTP_422_UNPROCESSABLE_ENTITY
# foi renomeado para HTTP_422_UNPROCESSABLE_CONTENT).
_STATUS_422 = 422
_STATUS_404 = status.HTTP_404_NOT_FOUND

_STATUS_POR_CODIGO: dict[str, int] = {
    CNPJInvalido.codigo: _STATUS_422,
    CNPJNaoConfere.codigo: _STATUS_422,
    CompetenciaInvalida.codigo: _STATUS_422,
    SpedRegistroDesconhecido.codigo: _STATUS_422,
    SpedFormatoInvalido.codigo: _STATUS_422,
    ArquivoSpedNaoEncontrado.codigo: _STATUS_404,
}


def registrar_handlers(app: FastAPI) -> None:
    """Registra os handlers globais de excecao no app FastAPI."""

    @app.exception_handler(ErroDominio)
    async def _handler_erro_dominio(_request: Request, exc: ErroDominio) -> JSONResponse:
        """Erros de regra de negocio: status derivado do codigo estavel."""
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
        """Erro de banco: loga o detalhe e devolve mensagem generica."""
        logger.exception("erro de banco de dados", extra={"detalhe": str(exc)})
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErroResponse(
                codigo="ERRO_INTERNO",
                mensagem="Erro interno ao acessar os dados. Tente novamente em instantes.",
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def _handler_erro_generico(_request: Request, exc: Exception) -> JSONResponse:
        """Fallback: loga o detalhe e devolve mensagem generica.

        Erros nao-traduzidos (bug, dependencia indisponivel) caem aqui.
        Nunca devolvemos traceback nem mensagem interna.
        """
        logger.exception("erro nao tratado", extra={"detalhe": str(exc)})
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErroResponse(
                codigo="ERRO_INTERNO",
                mensagem="Erro interno. Tente novamente em instantes.",
            ).model_dump(),
        )


__all__ = ["registrar_handlers"]
