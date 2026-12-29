"""Entidade de dominio: usuario do escritorio de contabilidade."""

from __future__ import annotations

from dataclasses import dataclass

PAPEIS = frozenset({"ADMIN", "CONTADOR", "ANALISTA", "AUDITOR"})


@dataclass(frozen=True, slots=True)
class Usuario:
    """Usuario autenticavel e seu escopo de carteira.

    `carteira_cnpjs = None` significa **carteira inteira** (perfil ADMIN).
    """

    id: str
    usuario: str
    nome: str
    hash_senha: str
    papeis: frozenset[str] = frozenset()
    carteira_cnpjs: tuple[str, ...] | None = None
    ativo: bool = True

    @property
    def escopo_total(self) -> bool:
        """Informa se o usuario enxerga a carteira inteira."""
        return self.carteira_cnpjs is None

    @property
    def papeis_efetivos(self) -> frozenset[str]:
        """Papeis conhecidos (descarta papeis nao previstos)."""
        return self.papeis & PAPEIS
