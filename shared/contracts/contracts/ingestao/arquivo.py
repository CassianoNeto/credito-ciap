"""Contratos do ingestion-service: upload e estado de arquivos."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class TipoArquivo(StrEnum):
    """Natureza do arquivo ingerido."""

    SPED_FISCAL = "SPED_FISCAL"
    XML_ENTRADA = "XML_ENTRADA"


class StatusArquivo(StrEnum):
    """Ciclo de vida do arquivo no pipeline."""

    RECEBIDO = "RECEBIDO"
    VALIDADO = "VALIDADO"
    EM_PROCESSAMENTO = "EM_PROCESSAMENTO"
    PROCESSADO = "PROCESSADO"
    ERRO = "ERRO"


class UploadArquivoRequest(BaseModel):
    """Dados de entrada do upload de um arquivo."""

    model_config = ConfigDict(str_strip_whitespace=True)

    cnpj: str = Field(min_length=14, max_length=18, description="CNPJ da empresa dona do arquivo")
    tipo: TipoArquivo
    competencia: str = Field(
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="Competencia 'AAAA-MM'"
    )
    nome_original: str = Field(min_length=1, max_length=255)


class ArquivoResponse(BaseModel):
    """Estado de um arquivo ingerido."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    cnpj: str
    tipo: TipoArquivo
    competencia: str
    nome_original: str
    sha256: str
    tamanho_bytes: int
    status: StatusArquivo
    tentativas: int
    erro_texto: str | None = None
    criado_em: datetime
    processado_em: datetime | None = None


class UploadArquivoResponse(BaseModel):
    """Resposta do upload: o arquivo foi aceito e entrou na fila."""

    model_config = ConfigDict(frozen=True)

    arquivo: ArquivoResponse
    idempotency_key: str = Field(description="Chave de idempotencia do processamento")
    mensagem: str = Field(description="Mensagem em portugues para o usuario")
