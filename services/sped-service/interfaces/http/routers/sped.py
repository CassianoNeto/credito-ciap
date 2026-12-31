"""Rotas HTTP do sped-service.

Camada de traducao: HTTP <-> caso de uso. **Nenhuma regra de negocio aqui.**
O download do arquivo do storage acontece aqui (na borda), via port
`BuscadorBytesArquivo` injetada.
"""

from __future__ import annotations

import logging

from contracts.sped.processar_response import (
    ProcessarArquivoSpedRequest,
    ProcessarArquivoSpedResponse,
)
from fastapi import APIRouter, Query, status

from interfaces.http.dependencies import (
    BuscadorBytesDep,
    ObterBensCnpjDep,
    ParsearArquivoSpedDep,
)
from interfaces.http.schemas.sped_schema import (
    BensCnpjResponse,
    comando_parsear,
    consulta_bens,
    resposta_bens,
    resposta_processar,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/sped", tags=["sped"])


@router.post(
    "/arquivos/{arquivo_id}/processar",
    response_model=ProcessarArquivoSpedResponse,
    status_code=status.HTTP_200_OK,
)
async def processar_arquivo_sped(
    arquivo_id: str,
    request: ProcessarArquivoSpedRequest,
    caso_de_uso: ParsearArquivoSpedDep,
    buscador: BuscadorBytesDep,
) -> ProcessarArquivoSpedResponse:
    """Parseia o arquivo SPED do storage e persiste no SQLite do CNPJ.

    Rota interna: invocada pelo `processing-worker` via HTTP. O
    `arquivo_id` vem do path; os demais campos vem no body. O sped-service
    baixa o arquivo do storage via `BuscadorBytesArquivo` e delega tudo ao
    caso de uso (puro, sem I/O de rede).
    """
    comando = await comando_parsear(request, buscador)
    resultado = await caso_de_uso.execute(comando)
    logger.info(
        "SPED processado",
        extra={
            "arquivo_id": arquivo_id,
            "cnpj": resultado.cnpj,
            "competencia": resultado.competencia,
            "itens_total": resultado.itens_total,
            "itens_processados": resultado.itens_processados,
            "erros": len(resultado.erros),
            "trace_id": request.trace_id,
        },
    )
    return resposta_processar(arquivo_id, resultado)


@router.get(
    "/{cnpj}/bens",
    response_model=BensCnpjResponse,
)
async def listar_bens_cnpj(
    cnpj: str,
    caso_de_uso: ObterBensCnpjDep,
    competencia: str = Query(
        ...,
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="Competencia no formato AAAA-MM",
    ),
) -> BensCnpjResponse:
    """Lista os bens cadastrados, movimentos e saldos CIAP do CNPJ.

    Usado pelo dashboard e debug. Apenas leitura: o sped-service NAO
    emite sinais de progresso aqui (isso e papel do `analytics-service`).
    """
    resultado = await caso_de_uso.execute(consulta_bens(cnpj, competencia))
    return resposta_bens(resultado)


__all__ = ["router"]
