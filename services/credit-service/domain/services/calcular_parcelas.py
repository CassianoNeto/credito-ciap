"""Domain service que gera as 48 parcelas de um bem.

A regra do rateio 1/48 (regra 02): o credito do bem e dividido em 48
parcelas iguais, quantizadas a 2 casas com `ROUND_HALF_UP`. A 48a parcela
absorve o residuo de centavos, para que a soma das 48 feche exatamente no
valor base - nunca ha erro acumulado.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from domain.constantes import CEM_CENTAVOS, TOTAL_PARCELAS_CIAP
from domain.value_objects.competencia import Competencia
from domain.value_objects.parcela_ciap import ParcelaCiap


class CalcularParcelasCiap:
    """Gera as 48 parcelas de apropriacao de um bem.

    A primeira parcela vence na competencia da aquisicao e a 48a, 47 meses
    depois. Um bem integralizado (credito base zero) gera 48 parcelas de
    valor zero - sem falha.
    """

    def calcular(self, valor_base: Decimal, data_aquisicao: date) -> tuple[ParcelaCiap, ...]:
        """Devolve as 48 parcelas do bem, em ordem crescente de numero."""
        base = valor_base.quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP)
        if base < 0:
            raise ValueError(f"credito base do bem nao pode ser negativo, recebido {base}")

        valor_parcela = (base / TOTAL_PARCELAS_CIAP).quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP)
        competencia_base = Competencia.de_data(data_aquisicao)

        parcelas: list[ParcelaCiap] = []
        soma = Decimal("0.00")
        for numero in range(1, TOTAL_PARCELAS_CIAP + 1):
            if numero == TOTAL_PARCELAS_CIAP:
                valor = base - soma
            else:
                valor = valor_parcela
                soma += valor
            parcelas.append(
                ParcelaCiap(
                    numero=numero,
                    valor=valor,
                    competencia=competencia_base.mais_meses(numero - 1),
                )
            )
        return tuple(parcelas)
