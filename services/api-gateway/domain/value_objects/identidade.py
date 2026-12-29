"""Identidade do usuario autenticado (value object puro).

A identidade e resolvida **uma vez**, no gateway, e propagada aos servicos
a jusante por cabecalhos. Os microsservicos de dominio aplicam o escopo de
CNPJ no proprio acesso a dados (defesa em profundidade): esconder o botao no
front nao e seguranca.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from domain.exceptions.autorizacao import PermissaoNegada

PAPEIS = frozenset({"ADMIN", "CONTADOR", "ANALISTA", "AUDITOR"})

CABECALHO_USUARIO = "X-User-Id"
CABECALHO_PAPEIS = "X-User-Roles"
CABECALHO_ESCOPO = "X-User-Scope"

ESCOPO_TOTAL = "*"


@dataclass(frozen=True, slots=True)
class Identidade:
    """Identidade do usuario, resolvida a partir do token Bearer.

    `escopo_cnpjs = None` significa **sem restricao** (perfis administrativos).
    """

    usuario_id: str
    papeis: frozenset[str] = field(default_factory=frozenset)
    escopo_cnpjs: tuple[str, ...] | None = None

    @property
    def escopo_total(self) -> bool:
        """Informa se o usuario enxerga a carteira inteira."""
        return self.escopo_cnpjs is None

    def tem_papel(self, papel: str) -> bool:
        """Informa se o usuario possui o papel (ADMIN possui todos)."""
        return "ADMIN" in self.papeis or papel in self.papeis

    def exige_papeis(self, *papeis: str) -> None:
        """Levanta `PermissaoNegada` se o usuario nao tiver nenhum dos papeis."""
        if not any(self.tem_papel(papel) for papel in papeis):
            raise PermissaoNegada(f"Requer um destes papeis: {', '.join(papeis)}")

    @property
    def cabecalhos(self) -> dict[str, str]:
        """Cabecalhos de identidade propagados aos servicos a jusante."""
        escopo = ESCOPO_TOTAL if self.escopo_total else ",".join(self.escopo_cnpjs or ())
        return {
            CABECALHO_USUARIO: self.usuario_id,
            CABECALHO_PAPEIS: ",".join(sorted(self.papeis)),
            CABECALHO_ESCOPO: escopo,
        }
