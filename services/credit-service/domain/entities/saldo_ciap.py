"""Entidade de saldo de credito de uma empresa em uma competencia."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from domain.constantes import CEM_CENTAVOS
from domain.value_objects.competencia import Competencia


@dataclass(frozen=True, slots=True)
class SaldoCiap:
    """Saldo de credito de ICMS sobre imobilizado em uma competencia.

    `saldo_final` e derivado: `saldo_anterior + entradas - estornos - perdas`.
    Derivar em vez de armazenar impede que o saldo gravado diverga das
    parcelas que o compoem.
    """

    cnpj: str
    competencia: Competencia
    saldo_anterior: Decimal
    entradas: Decimal
    estornos: Decimal
    perdas: Decimal
    total_parcelas: int
    limite_apropriacao: Decimal | None = None
    excedeu_limite: bool = False

    @property
    def saldo_final(self) -> Decimal:
        """Saldo remanescente do CIAP ao fim da competencia."""
        total = self.saldo_anterior + self.entradas - self.estornos - self.perdas
        return total.quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP)
