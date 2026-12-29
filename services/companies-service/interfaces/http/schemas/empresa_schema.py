"""Conversao entre os contratos compartilhados (Pydantic) e os DTOs da aplicacao.

Esta e a unica fronteira onde os dois mundos se encontram. O mapeamento fica
na camada de interfaces, para que nem o dominio nem a aplicacao dependam do
contrato de transporte.
"""

from __future__ import annotations

from contracts.common.tipos import RegimeTributario as RegimeContrato
from contracts.common.tipos import Uf
from contracts.empresas.empresa import AtualizarEmpresaRequest, CriarEmpresaRequest, EmpresaResponse

from application.dto.empresa_dto import (
    AtualizarEmpresaComando,
    CadastrarEmpresaComando,
    EmpresaResultado,
    ListarEmpresasConsulta,
)
from domain.entities.regime_vigencia import RegimeTributario as RegimeDominio
from domain.value_objects.cnpj import CNPJ


def comando_cadastro(request: CriarEmpresaRequest) -> CadastrarEmpresaComando:
    """Converte o contrato de entrada do cadastro no comando de aplicacao."""
    return CadastrarEmpresaComando(
        cnpj=CNPJ(request.cnpj),
        razao_social=request.razao_social,
        uf=request.uf.value,
        municipio=request.municipio,
        regime_tributario=RegimeDominio(request.regime_tributario.value),
        nome_fantasia=request.nome_fantasia,
        inscricao_estadual=request.inscricao_estadual,
        situacao=request.situacao,
        contador_responsavel=request.contador_responsavel,
        data_abertura=request.data_abertura,
    )


def comando_atualizacao(request: AtualizarEmpresaRequest, cnpj: CNPJ) -> AtualizarEmpresaComando:
    """Converte o contrato de entrada da atualizacao no comando de aplicacao."""
    return AtualizarEmpresaComando(
        cnpj=cnpj,
        razao_social=request.razao_social,
        nome_fantasia=request.nome_fantasia,
        inscricao_estadual=request.inscricao_estadual,
        uf=request.uf.value if request.uf else None,
        municipio=request.municipio,
        regime_tributario=(
            RegimeDominio(request.regime_tributario.value) if request.regime_tributario else None
        ),
        situacao=request.situacao,
        contador_responsavel=request.contador_responsavel,
        data_abertura=request.data_abertura,
    )


def consulta_listagem(
    *,
    uf: str | None,
    regime_tributario: str | None,
    situacao: str | None,
    busca: str | None,
    escopo_cnpjs: tuple[str, ...] | None,
    pagina: int,
    tamanho: int,
) -> ListarEmpresasConsulta:
    """Monta a consulta de listagem a partir dos parametros da requisição."""
    return ListarEmpresasConsulta(
        uf=uf,
        regime_tributario=regime_tributario,
        situacao=situacao,
        busca=busca,
        escopo_cnpjs=escopo_cnpjs,
        pagina=pagina,
        tamanho=tamanho,
    )


def resposta_empresa(resultado: EmpresaResultado) -> EmpresaResponse:
    """Converte o DTO de saida da aplicacao no contrato de resposta."""
    return EmpresaResponse(
        id=resultado.id,
        cnpj=resultado.cnpj,
        razao_social=resultado.razao_social,
        nome_fantasia=resultado.nome_fantasia,
        inscricao_estadual=resultado.inscricao_estadual,
        uf=Uf(resultado.uf),
        municipio=resultado.municipio,
        regime_tributario=RegimeContrato(resultado.regime_tributario.value),
        situacao=resultado.situacao,
        contador_responsavel=resultado.contador_responsavel,
        data_abertura=resultado.data_abertura,
        criada_em=resultado.criada_em,
        atualizada_em=resultado.atualizada_em,
    )
