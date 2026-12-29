"""Caso de uso: obter uma empresa pelo CNPJ."""

from __future__ import annotations

from application.dto.empresa_dto import EmpresaResultado
from application.ports.repositories import RepositorioEmpresa
from domain.exceptions.empresa import EmpresaNaoEncontrada
from domain.value_objects.cnpj import CNPJ


class ObterEmpresaUseCase:
    """Busca uma empresa pelo CNPJ, Lancando erro de dominio quando nao existe."""

    def __init__(self, repositorio: RepositorioEmpresa) -> None:
        self._repositorio = repositorio

    async def execute(self, cnpj: CNPJ) -> EmpresaResultado:
        """Devolve a empresa encontrada."""
        empresa = await self._repositorio.obter_por_cnpj(cnpj)
        if empresa is None:
            raise EmpresaNaoEncontrada(str(cnpj))
        return EmpresaResultado.de_entidade(empresa)
