"""Value object da parcela de apropriacao do credito (1 a 48)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from domain.constantes import CEM_CENTAVOS, TOTAL_PARCELAS_CIAP
from domain.exceptions.credito import ParcelaCiapInvalida
from domain.value_objects.competencia import Competencia


@dataclass(frozen=True, slots=True)
class ParcelaCiap:
    """Parcela de apropriacao do credito sobre imobilizado.

    `numero` vai de 1 a 48 (rateio 1/48) e `competencia` e o mes em que a
    parcela se torna apropriavel.
    """

    numero: int
    valor: Decimal
    competencia: Competencia

    def __post_init__(self) -> None:
        if not 1 <= self.numero <= TOTAL_PARCELAS_CIAP:
            raise ParcelaCiapInvalida(
                f"numero da parcela deve estar em 1..{TOTAL_PARCELAS_CIAP}, recebido {self.numero}"
            )
        object.__setattr__(self, "valor", self.valor.quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP))
