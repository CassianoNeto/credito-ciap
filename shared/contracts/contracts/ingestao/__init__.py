"""Contratos do ingestion-service."""

from contracts.ingestao.arquivo import (
    ArquivoResponse,
    StatusArquivo,
    TipoArquivo,
    UploadArquivoRequest,
    UploadArquivoResponse,
)

__all__ = [
    "ArquivoResponse",
    "StatusArquivo",
    "TipoArquivo",
    "UploadArquivoRequest",
    "UploadArquivoResponse",
]
