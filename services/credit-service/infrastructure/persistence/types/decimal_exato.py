"""Tipos de persistencia com precisao decimal exata no SQLite.

O SQLite **nao tem tipo decimal nativo**: o `Numeric` do SQLAlchemy, no
dialeto SQLite, converte `Decimal` para `float64` no bind. Isso coloca
precisao de ponto flutuante no caminho de valores fiscais e faz o `SUM()`
acumular erro - inaceitavel para a apuracao 1/48.

`DecimalExato` grava o valor como **inteiro escalado** (`valor * 10**escala`):
o bind e exato e a aritmetica em SQL permanece exata, porque o storage e
INTEGER. O `ROUND_HALF_UP` e aplicado **na fronteira** (na gravacao).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import BigInteger
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

ESCALA_MONETARIA = 2
"""Casas decimais de valores monetarios (centavos)."""

ESCALA_INDICE = 6
"""Casas decimais do indice de participacao (0..1)."""


class DecimalExato(TypeDecorator[Decimal]):
    """Persiste `Decimal` como inteiro escalado (sem float no caminho).

    Exemplo: `DecimalExato(2)` grava `Decimal("1234.56")` como `123456`.
    """

    impl = BigInteger
    cache_ok = True

    def __init__(self, escala: int = ESCALA_MONETARIA) -> None:
        self.escala = escala
        self.fator = 10**escala
        super().__init__()

    @property
    def _static_cache_key(self) -> tuple[object, ...]:
        """Inclui a escala na chave de cache do SQLAlchemy."""
        return (self.__class__, self.escala)

    def process_bind_param(self, value: Decimal | None, _dialect: Dialect) -> int | None:
        """Converte `Decimal` para o inteiro escalado armazenado."""
        if value is None:
            return None
        escalado = value * self.fator
        return int(escalado.quantize(Decimal(1), rounding=ROUND_HALF_UP))

    def process_result_value(self, value: int | None, _dialect: Dialect) -> Decimal | None:
        """Converte o inteiro escalado de volta para `Decimal`."""
        if value is None:
            return None
        escala_decimal = Decimal(1).scaleb(-self.escala)
        return (Decimal(value) / Decimal(self.fator)).quantize(
            escala_decimal, rounding=ROUND_HALF_UP
        )

    def __repr__(self) -> str:
        return f"DecimalExato(escala={self.escala})"


__all__ = ["ESCALA_INDICE", "ESCALA_MONETARIA", "DecimalExato"]
