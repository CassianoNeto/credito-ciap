"""Value object de competencia (ano-mes).

Ordenavel, para permitir comparacoes e janelas. O ano segue o intervalo
2000..2100 (consistente com `contracts/common/tipos.py`).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, order=True)
class Competencia:
    """Competencia mensal de um arquivo fiscal (SPED/XML)."""

    ano: int
    mes: int

    def __post_init__(self) -> None:
        if not 2000 <= self.ano <= 2100:
            raise ValueError(f"ano de competencia invalido: {self.ano}")
        if not 1 <= self.mes <= 12:
            raise ValueError(f"mes de competencia invalido: {self.mes}")

    @classmethod
    def de_string(cls, valor: str) -> Competencia:
        """Constroi a competencia a partir do formato canonico 'AAAA-MM'."""
        try:
            ano, mes = valor.split("-")
        except ValueError as exc:
            raise ValueError(f"competencia invalida: {valor!r}. Use o formato 'AAAA-MM'") from exc
        return cls(ano=int(ano), mes=int(mes))

    @property
    def valor(self) -> str:
        """Representacao canonica 'AAAA-MM'."""
        return f"{self.ano:04d}-{self.mes:02d}"

    @property
    def primeiro_dia(self) -> date:
        """Primeiro dia do mes da competencia."""
        return date(self.ano, self.mes, 1)

    def __str__(self) -> str:
        return self.valor
