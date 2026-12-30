"""Rotas HTTP do ingestion-service.

Camada de traducao HTTP <-> caso de uso. **Nenhuma regra de negocio aqui.**
"""

from __future__ import annotations

import logging
from typing import Annotated

from contracts.ingestao.arquivo import ArquivoResponse, UploadArquivoResponse
from contracts.ingestao.lote_xml import LoteXmlResumo
from contracts.ingestao.upload_form import UploadArquivoForm
from fastapi import APIRouter, File, Form, Path, UploadFile, status

from infrastructure.adapters.fonte_upload_http import FonteUploadHttp
from interfaces.http.dependencies import (
    ObterArquivoDep,
    ObterLoteDep,
    RegistrarArquivoDep,
)
from interfaces.http.schemas.arquivo_schema import (
    comando_registrar_arquivo,
    resposta_arquivo,
    resposta_lote_consulta,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/ingestao", tags=["ingestao"])


@router.post(
    "/arquivos",
    response_model=UploadArquivoResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Registra o upload de um arquivo (SPED ou XML)",
)
async def registrar_arquivo(
    caso_de_uso: RegistrarArquivoDep,
    cnpj: Annotated[str, Form(min_length=14, max_length=18)],
    tipo: Annotated[str, Form()],
    competencia: Annotated[str, Form(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")],
    nome_original: Annotated[str, Form(min_length=1, max_length=255)],
    arquivo: Annotated[UploadFile, File(description="Arquivo bruto (SPED .txt ou XML .xml)")],
) -> UploadArquivoResponse:
    """Recebe um arquivo via multipart/form-data, calcula SHA-256 em streaming,
    valida o formato, persiste no SQLite + MinIO e publica o `JobIngestao` na fila.

    Idempotente: o reenvio do mesmo arquivo (mesmo sha256) devolve `200` com
    o `arquivo_id` original, sem republicar.
    """
    from contracts.ingestao.arquivo import TipoArquivo

    form = UploadArquivoForm(
        cnpj=cnpj, tipo=TipoArquivo(tipo), competencia=competencia, nome_original=nome_original
    )

    fonte = FonteUploadHttp(arquivo)
    comando = comando_registrar_arquivo(
        cnpj=form.cnpj,
        tipo=form.tipo,
        competencia=form.competencia,
        nome_original=form.nome_original,
        chunks=fonte.chunks(tamanho_chunk=1024 * 1024),
        tamanho_total=arquivo.size,
    )
    resultado = await caso_de_uso.execute(comando, fonte=fonte)
    logger.info(
        "upload registrado",
        extra={
            "cnpj": resultado.arquivo.cnpj,
            "competencia": resultado.arquivo.competencia.valor,
            "arquivo_id": resultado.arquivo.id,
            "idempotente": resultado.idempotente,
            "tipo": resultado.arquivo.tipo.value,
        },
    )
    return resposta_arquivo(resultado)


@router.get(
    "/arquivos/{arquivo_id}",
    response_model=ArquivoResponse,
    summary="Consulta um arquivo por id",
)
async def obter_arquivo(
    arquivo_id: Annotated[str, Path(min_length=1, max_length=36)],
    caso_de_uso: ObterArquivoDep,
) -> ArquivoResponse:
    """Devolve os metadados de um arquivo ingerido."""
    from domain.exceptions.ingestao import ArquivoNaoEncontrado
    from interfaces.http.schemas.arquivo_schema import _arquivo_para_response

    resultado = await caso_de_uso.execute(arquivo_id)
    if resultado.arquivo is None:
        raise ArquivoNaoEncontrado(arquivo_id)
    return _arquivo_para_response(resultado.arquivo)


@router.get(
    "/lotes/{lote_id}",
    response_model=LoteXmlResumo,
    summary="Consulta um lote de XMLs por id",
)
async def obter_lote(
    lote_id: Annotated[str, Path(min_length=1, max_length=36)],
    caso_de_uso: ObterLoteDep,
) -> LoteXmlResumo:
    """Devolve o manifesto de um lote com seus arquivos."""
    resultado = await caso_de_uso.execute(lote_id)
    assert resultado.lote is not None
    return resposta_lote_consulta(resultado.lote, resultado.lote.arquivos)
