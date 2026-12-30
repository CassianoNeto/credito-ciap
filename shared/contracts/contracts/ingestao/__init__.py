"""Contratos do ingestion-service."""

from contracts.ingestao.arquivo import (
    ArquivoResponse,
    StatusArquivo,
    TipoArquivo,
    UploadArquivoRequest,
    UploadArquivoResponse,
)
from contracts.ingestao.job_ingestao import JobIngestao, ModoJob
from contracts.ingestao.lote_xml import LoteXmlResumo
from contracts.ingestao.upload_form import UploadArquivoForm

__all__ = [
    "ArquivoResponse",
    "JobIngestao",
    "LoteXmlResumo",
    "ModoJob",
    "StatusArquivo",
    "TipoArquivo",
    "UploadArquivoForm",
    "UploadArquivoRequest",
    "UploadArquivoResponse",
]
