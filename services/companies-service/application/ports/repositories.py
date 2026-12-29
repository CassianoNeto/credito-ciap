"""Ports de saida do companies-service.

Interfaces das dependencias externas. Implementadas em `infrastructure/`.
"""

from __future__ import annotations

from datetime import date
from typing import Protocol

from domain.entities.empresa import Empresa
from domain.value_objects.cnpj import CNPJ


class RepositorioEmpresa(Protocol):
    """Persistencia das empresas da carteira."""

    async def obter_por_cnpj(self, cnpj: CNPJ) -> Empresa | None:
        """Busca a empresa pelo CNPJ. Devolve None quando nao existe."""
        ...

    async def obter_por_id(self, empresa_id: str) -> Empresa | None:
        """Busca a empresa pelo identificador. Devolve None quando nao existe."""
        ...

    async def salvar(self, empresa: Empresa) -> None:
        """Persiste a empresa, substituting ou inserindo conforme a chave natural."""
        ...

    async def listar(
        self,
        *,
        uf: str | None = None,
        regime_tributario: str | None = None,
        situacao: str | None = None,
        busca: str | None = None,
        escopo_cnpjs: tuple[str, ...] | None = None,
        pagina: int = 1,
        tamanho: int = 50,
    ) -> tuple[list[Empresa], int]:
        """Lista as empresas com filtros opcionais.

        Devolve a pagina de empresas e o total de itens, ignorando a paginacao.
        `escopo_cnpjs` restringe o resultado as empresas da carteira do usuario.
        """
        ...


class Relogio(Protocol):
    """Fonte de data e hora. Injetada para manter os testes deterministicos."""

    def agora(self) -> date:
        """Data corrente (UTC)."""
        ...


class GeradorId(Protocol):
    """Gerador de identificadores unicos."""

    def novo(self) -> str:
        """Gera um identificador unico (UUID v4 em formato canonico)."""
        ...
