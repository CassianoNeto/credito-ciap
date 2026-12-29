"""Envelope de erro padronizado da API."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class DetalheErro(BaseModel):
    """Detalhe de um erro de validacao."""

    model_config = ConfigDict(frozen=True)

    campo: str = Field(description="Caminho do campo, em notacao pontada")
    mensagem: str


class ErroResponse(BaseModel):
    """Corpo padronizado de erro devolvido por todos os microsservicos."""

    model_config = ConfigDict(frozen=True)

    codigo: str = Field(description="Codigo estavel do erro, em SNAKE_CASE")
    mensagem: str = Field(description="Mensagem legivel em portugues, sem detalhe interno")
    trace_id: str | None = Field(
        default=None, description="Correlaciona o erro com os logs do servidor"
    )
    detalhes: list[DetalheErro] = Field(default_factory=list)
