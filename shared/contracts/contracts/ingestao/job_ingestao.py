"""Contrato do job publicado pelo ingestion-service no Redis Streams.

Este e o payload consumido pelo `processing-worker` a partir do stream
`ciap:jobs`. A granularidade e **hibrida**:

* **SPED Fiscal**: 1 `JobIngestao` por arquivo (`modo = INDIVIDUAL`),
  com a chave do SPED no MinIO em `storage_keys` (tupla de 1 item).
  A idempotencia e por `sha256` do conteudo bruto.
* **XML de entrada**: 1 `JobIngestao` por **manifesto** de lote
  (`modo = LOTE`), com a tupla `storage_keys` contendo a chave de cada
  XML do lote no MinIO. A idempotencia do manifesto e por
  `idempotency_key` (hash da concatenacao ordenada dos sha256 dos
  arquivos do lote).

O `schema_version` e explicito: mudancas incompativeis exigem `v3`.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from contracts.ingestao.arquivo import TipoArquivo


class ModoJob(StrEnum):
    """Granularidade do job publicado na fila.

    * `INDIVIDUAL`: 1 arquivo = 1 mensagem (usado para SPED Fiscal).
    * `LOTE`: 1 manifesto de varios arquivos = 1 mensagem (usado para
      XMLs de entrada do mesmo `cnpj` + `competencia`).
    """

    INDIVIDUAL = "INDIVIDUAL"
    LOTE = "LOTE"


class JobIngestao(BaseModel):
    """Payload publicado no Redis Stream `ciap:jobs`.

    O `processing-worker` consome esta estrutura e deriva o
    `JobProcessamento` interno.
    """

    model_config = ConfigDict(frozen=True)

    schema_version: int = Field(
        default=2,
        description="Versao do schema do payload. Mudanca incompativel => v3.",
    )
    job_id: str = Field(
        min_length=1,
        max_length=64,
        description=(
            "Identificador do recurso a processar: arquivo_id (INDIVIDUAL) ou lote_id (LOTE)."
        ),
    )
    cnpj: str = Field(
        min_length=14,
        max_length=18,
        description="CNPJ da empresa dona do arquivo, com 14 digitos normalizados.",
    )
    competencia: str = Field(
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="Competencia do arquivo no formato canonico 'AAAA-MM'.",
    )
    tipo: TipoArquivo = Field(description="Natureza do arquivo: SPED Fiscal ou XML de entrada.")
    modo: ModoJob = Field(
        description="Granularidade do job: INDIVIDUAL (1 arquivo) ou LOTE (N XMLs)."
    )
    idempotency_key: str = Field(
        min_length=1,
        max_length=128,
        description=(
            "Chave de idempotencia do processamento. Para INDIVIDUAL, e o sha256 do arquivo. "
            "Para LOTE, e o hash deterministico do manifesto (ordenado por storage_key)."
        ),
    )
    trace_id: str = Field(
        min_length=1,
        max_length=64,
        description="Identificador de correlacao log, propagado desde o gateway.",
    )
    storage_keys: tuple[str, ...] = Field(
        description=(
            "Chaves dos arquivos no MinIO. Para INDIVIDUAL, tupla de 1 item. "
            "Para LOTE, tupla com 1..N chaves dos XMLs do manifesto."
        ),
    )
    publicado_em: datetime = Field(description="Instante de publicacao do job na fila (UTC).")

    @field_validator("storage_keys")
    @classmethod
    def _validar_storage_keys(cls, valor: tuple[str, ...]) -> tuple[str, ...]:
        """Garante ao menos 1 chave e remove vazios/duplicatas preservando a ordem."""
        if not valor:
            raise ValueError("storage_keys nao pode ser vazio")
        normalizadas = tuple(chave.strip() for chave in valor if chave.strip())
        if not normalizadas:
            raise ValueError("storage_keys contem apenas entradas em branco")
        if len(set(normalizadas)) != len(normalizadas):
            raise ValueError("storage_keys contem duplicatas")
        return normalizadas

    @field_validator("cnpj")
    @classmethod
    def _normalizar_cnpj(cls, valor: str) -> str:
        """Aceita CNPJ formatado ou com 14 digitos; normaliza para 14 digitos."""
        digitos = "".join(caractere for caractere in valor if caractere.isdigit())
        if len(digitos) != 14:
            raise ValueError("cnpj deve conter 14 digitos")
        return digitos
