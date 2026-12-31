"""Domain service da perda por nao tributacao.

Quando o indice de participacao do bem e menor que 1, parte do ICMS gerado
nao pode ser apropriada: essa e a **perda** da competencia, que reduz o
saldo do CIAP proporcionalmente (regra 02).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from domain.constantes import CEM_CENTAVOS
from domain.value_objects.indice_participacao import IndiceParticipacao

UM = Decimal("1")


class CalcularPerdaParticipacao:
    """Calcula a parcela do credito que se perde por nao tributacao."""

    def calcular(self, *, credito_base: Decimal, indice: IndiceParticipacao) -> Decimal:
        """Perda = `credito_base x (1 - indice_participacao)`."""
        if credito_base <= 0 or indice.eh_total:
            return Decimal("0.00")
        perda = credito_base * (UM - indice.valor)
        return perda.quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP)
