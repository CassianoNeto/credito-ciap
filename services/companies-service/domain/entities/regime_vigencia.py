"""Entidade de dominio: regime tributario com vigencia.

O regime pode ser optante no ano-calendario, portanto nao e um campo estatico
da empresa: e um historico de vigencias.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class RegimeTributario(StrEnum):
    """Regimes de tributacao do lucro."""

    REAL = "REAL"
    PRESUMIDO = "PRESUMIDO"

    @property
    def limita_apropriacao(self) -> bool:
        """Presumido tem apropiacao limitada do credito sobre imobilizado.

        Fundamento: Lei 9.249/1995, art. 26, §3º, III.
        """
        return self is RegimeTributario.PRESUMIDO

    @property
    def meses_apropriacao(self) -> int:
        """Prazo de apropiacao do credito em meses (1..48)."""
        return 48


@dataclass(frozen=True)
class RegimeVigencia:
    """Vigencia de um regime tributario para uma empresa."""

    regime: RegimeTributario
    vigente_de: date
    vigente_ate: date | None = None
    fundamento_legal: str | None = None

    def vigente_em(self, data: date) -> bool:
        """Informa se o regime esta vigente na data informada."""
        if data < self.vigente_de:
            return False
        return self.vigente_ate is None or data <= self.vigente_ate
