"""Caso de uso: listar as empresas da carteira."""

from __future__ import annotations

from application.dto.empresa_dto import (
    EmpresaResultado,
    ListarEmpresasConsulta,
    ListarEmpresasResultado,
)
from application.ports.repositories import RepositorioEmpresa


class ListarEmpresasUseCase:
    """Lista as empresas da carteira com filtros e paginacao.

    O escopo de CNPJ do usuario e aplicado **no repositorio** (no SQL), e nao
    como filtro posterior em Python.
    """

    def __init__(self, repositorio: RepositorioEmpresa) -> None:
        self._repositorio = repositorio

    async def execute(self, consulta: ListarEmpresasConsulta) -> ListarEmpresasResultado:
        """Devolve a pagina de empresas e o total de itens."""
        empresas, total = await self._repositorio.listar(
            uf=consulta.uf,
            regime_tributario=consulta.regime_tributario,
            situacao=consulta.situacao,
            busca=consulta.busca,
            escopo_cnpjs=consulta.escopo_cnpjs,
            pagina=consulta.pagina,
            tamanho=consulta.tamanho,
        )
        return ListarEmpresasResultado(
            empresas=tuple(EmpresaResultado.de_entidade(empresa) for empresa in empresas),
            total=total,
            pagina=consulta.pagina,
            tamanho=consulta.tamanho,
        )
