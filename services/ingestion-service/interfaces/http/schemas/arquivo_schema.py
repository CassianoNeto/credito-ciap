"""Traducao entre os contratos compartilhados (Pydantic) e os DTOs da aplicacao.

A camada de aplicacao nao conhece FastAPI nem Pydantic; os DTOs sao
dataclass puras. Esta camada e a unica fronteira onde os dois mundos se
encontram.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime

from contracts.common.tipos import Cnpj as CnpjContrato
from contracts.ingestao.arquivo import (
    ArquivoResponse,
    StatusArquivo,
    TipoArquivo,
    UploadArquivoResponse,
)
from contracts.ingestao.lote_xml import LoteXmlResumo

from application.dto.ingestao_dto import (
    RegistrarArquivoComando,
    RegistrarArquivoResultado,
    RegistrarLoteXmlResultado,
)
from domain.entities.arquivo import Arquivo
from domain.entities.lote_xml import LoteXml
from domain.value_objects.cnpj import CNPJ
from domain.value_objects.competencia import Competencia


def comando_registrar_arquivo(
    *,
    cnpj: str,
    tipo: TipoArquivo,
    competencia: str,
    nome_original: str,
    chunks: AsyncIterator[bytes],
    tamanho_total: int | None,
) -> RegistrarArquivoComando:
    """Constroi o comando de aplicacao a partir dos campos validados do form."""
    return RegistrarArquivoComando(
        cnpj=CNPJ(cnpj),
        tipo=tipo,
        competencia=Competencia.de_string(competencia),
        nome_original=nome_original,
        chunks=chunks,
        tamanho_total=tamanho_total,
    )


def resposta_arquivo(resultado: RegistrarArquivoResultado) -> UploadArquivoResponse:
    """Converte o resultado do caso de uso em `UploadArquivoResponse` (contrato HTTP)."""
    return UploadArquivoResponse(
        arquivo=_arquivo_para_response(resultado.arquivo),
        idempotency_key=resultado.arquivo.sha256,
        mensagem=(
            "Arquivo ja ingerido anteriormente (idempotente)"
            if resultado.idempotente
            else "Arquivo recebido e em processamento"
        ),
    )


def resposta_arquivo_direto(arquivo: Arquivo, *, idempotente: bool) -> UploadArquivoResponse:
    """Converte uma entidade Arquivo direto em resposta HTTP."""
    return UploadArquivoResponse(
        arquivo=_arquivo_para_response(arquivo),
        idempotency_key=arquivo.sha256,
        mensagem=(
            "Arquivo ja ingerido anteriormente (idempotente)"
            if idempotente
            else "Arquivo recebido e em processamento"
        ),
    )


def resposta_lote(resultado: RegistrarLoteXmlResultado) -> LoteXmlResumo:
    """Converte o resultado do caso de uso de lote em `LoteXmlResumo` (contrato HTTP)."""
    return _lote_para_resumo(resultado.lote, arquivos=tuple(a for a in resultado.lote.arquivos))


def resposta_lote_consulta(lote: LoteXml, arquivos: tuple[Arquivo, ...]) -> LoteXmlResumo:
    return _lote_para_resumo(lote, arquivos=arquivos)


def _arquivo_para_response(arquivo: Arquivo) -> ArquivoResponse:
    return ArquivoResponse(
        id=arquivo.id,
        cnpj=str(arquivo.cnpj),
        tipo=arquivo.tipo,
        competencia=arquivo.competencia.valor,
        nome_original=arquivo.nome_original,
        sha256=arquivo.sha256,
        tamanho_bytes=arquivo.tamanho_bytes,
        status=arquivo.status,
        tentativas=arquivo.tentativas,
        erro_texto=arquivo.erro_texto,
        criado_em=arquivo.criado_em if arquivo.criado_em is not None else _epoch(),
        processado_em=arquivo.processado_em,
    )


def _lote_para_resumo(lote: LoteXml, *, arquivos: tuple[Arquivo, ...]) -> LoteXmlResumo:
    return LoteXmlResumo(
        id=lote.id,
        cnpj=str(lote.cnpj),
        competencia=lote.competencia.valor,
        quantidade=lote.quantidade,
        idempotency_key=lote.idempotency_key,
        criado_em=lote.criado_em,
        status_agregado=lote.status_agregado,
        arquivos=tuple(_arquivo_para_response(a) for a in arquivos),
    )


def _epoch() -> datetime:
    return datetime(1970, 1, 1, tzinfo=UTC)


__all__ = [
    "CnpjContrato",
    "StatusArquivo",
    "TipoArquivo",
    "comando_registrar_arquivo",
    "resposta_arquivo",
    "resposta_arquivo_direto",
    "resposta_lote",
    "resposta_lote_consulta",
]
