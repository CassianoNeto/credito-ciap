"""Paginacao e envelope de resposta compartilhados."""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")

TAMANHO_PAGINA_PADRAO = 50
TAMANHO_PAGINA_MAXIMO = 500


class PaginaRequest(BaseModel):
    """Parametros de paginacao de uma listagem."""

    model_config = ConfigDict(frozen=True)

    pagina: int = Field(default=1, ge=1, description="Numero da pagina, começando em 1")
    tamanho: int = Field(
        default=TAMANHO_PAGINA_PADRAO,
        ge=1,
        le=TAMANHO_PAGINA_MAXIMO,
        description="Quantidade de itens por pagina",
    )

    @property
    def offset(self) -> int:
        return (self.pagina - 1) * self.tamanho


class PaginaResponse[T](BaseModel):
    """Envelope de listagem paginada."""

    model_config = ConfigDict(frozen=True)

    itens: list[T]
    pagina: int
    tamanho: int
    total: int = Field(ge=0, description="Total de itens, ignorando a paginacao")

    @property
    def total_paginas(self) -> int:
        if self.total == 0:
            return 0
        return (self.total + self.tamanho - 1) // self.tamanho

    @property
    def tem_proxima(self) -> bool:
        return self.pagina < self.total_paginas
