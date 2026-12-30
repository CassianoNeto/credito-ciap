"""Contratos de consulta de arquivos e lotes XML.

Respostas para `GET /api/v1/ingestao/arquivos/{id}` e
`GET /api/v1/ingestao/lotes/{id}`.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from contracts.ingestao.arquivo import ArquivoResponse, StatusArquivo


class LoteXmlResumo(BaseModel):
    """Resumo de um lote de XMLs agrupados por `cnpj` + `competencia`.

    A consulta por id devolve o lote com os arquivos que ele agrega.
    """

    model_config = ConfigDict(frozen=True)

    id: str = Field(description="Identificador unico do lote (UUID v4).")
    cnpj: str = Field(min_length=14, max_length=14, description="CNPJ dono do lote (14 digitos).")
    competencia: str = Field(
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="Competencia dos XMLs do lote.",
    )
    quantidade: int = Field(ge=1, description="Quantidade de arquivos no manifesto.")
    idempotency_key: str = Field(description="Chave de idempotencia do manifesto.")
    criado_em: datetime = Field(description="Instante de criacao do lote (UTC).")
    status_agregado: StatusArquivo = Field(
        description=(
            "Status agregado do lote: PROCESSADO se todos os arquivos estao PROCESSADOS, "
            "ERRO se todos estao em ERRO, EM_PROCESSAMENTO caso contrario."
        ),
    )
    arquivos: tuple[ArquivoResponse, ...] = Field(
        default_factory=tuple,
        description="Arquivos que compoem o manifesto, na ordem do upload.",
    )
