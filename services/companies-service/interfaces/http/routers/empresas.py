"""Rotas HTTP do companies-service.

Camada de traducao: HTTP <-> caso de uso. **Nenhuma regra de negocio aqui.**
"""

from __future__ import annotations

import logging

from contracts.common.paginacao import PaginaResponse
from contracts.empresas.empresa import AtualizarEmpresaRequest, CriarEmpresaRequest, EmpresaResponse
from fastapi import APIRouter, Query, status

from domain.value_objects.cnpj import CNPJ
from interfaces.http.dependencies import (
    AtualizarEmpresaDep,
    CadastrarEmpresaDep,
    EscopoCnpjsDep,
    ListarEmpresasDep,
    ObterEmpresaDep,
)
from interfaces.http.schemas.empresa_schema import (
    comando_atualizacao,
    comando_cadastro,
    consulta_listagem,
    resposta_empresa,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/empresas", tags=["empresas"])


@router.post("", response_model=EmpresaResponse, status_code=status.HTTP_201_CREATED)
async def cadastrar_empresa(
    request: CriarEmpresaRequest,
    caso_de_uso: CadastrarEmpresaDep,
) -> EmpresaResponse:
    """Cadastra uma empresa na carteira."""
    resultado = await caso_de_uso.execute(comando_cadastro(request))
    logger.info(
        "empresa cadastrada",
        extra={"cnpj": resultado.cnpj, "empresa_id": resultado.id},
    )
    return resposta_empresa(resultado)


@router.get("", response_model=PaginaResponse[EmpresaResponse])
async def listar_empresas(
    caso_de_uso: ListarEmpresasDep,
    escopo_cnpjs: EscopoCnpjsDep,
    uf: str | None = Query(default=None, max_length=2, description="Filtra por UF"),
    regime_tributario: str | None = Query(default=None, description="Filtra por regime"),
    situacao: str | None = Query(default=None, description="Filtra por situacao"),
    busca: str | None = Query(
        default=None, max_length=120, description="Busca por razao social ou CNPJ"
    ),
    pagina: int = Query(default=1, ge=1),
    tamanho: int = Query(default=50, ge=1, le=500),
) -> PaginaResponse[EmpresaResponse]:
    """Lista as empresas da carteira visivel ao usuario."""
    consulta = consulta_listagem(
        uf=uf,
        regime_tributario=regime_tributario,
        situacao=situacao,
        busca=busca,
        escopo_cnpjs=escopo_cnpjs,
        pagina=pagina,
        tamanho=tamanho,
    )
    resultado = await caso_de_uso.execute(consulta)
    return PaginaResponse[EmpresaResponse](
        itens=[resposta_empresa(empresa) for empresa in resultado.empresas],
        pagina=resultado.pagina,
        tamanho=resultado.tamanho,
        total=resultado.total,
    )


@router.get("/{cnpj}", response_model=EmpresaResponse)
async def obter_empresa(cnpj: str, caso_de_uso: ObterEmpresaDep) -> EmpresaResponse:
    """Devolve uma empresa pelo CNPJ."""
    resultado = await caso_de_uso.execute(CNPJ(cnpj))
    return resposta_empresa(resultado)


@router.patch("/{cnpj}", response_model=EmpresaResponse)
async def atualizar_empresa(
    cnpj: str,
    request: AtualizarEmpresaRequest,
    caso_de_uso: AtualizarEmpresaDep,
) -> EmpresaResponse:
    """Atualiza os dados cadastrais de uma empresa."""
    resultado = await caso_de_uso.execute(comando_atualizacao(request, CNPJ(cnpj)))
    logger.info("empresa atualizada", extra={"cnpj": resultado.cnpj, "empresa_id": resultado.id})
    return resposta_empresa(resultado)


@router.get("/{cnpj}/validacao", response_model=dict)
async def validar_cnpj(cnpj: str) -> dict[str, object]:
    """Valida o formato e o digito verificador de um CNPJ."""
    cnpj_valido = CNPJ(cnpj)
    return {"cnpj": str(cnpj_valido), "formatado": cnpj_valido.formatado, "valido": True}
