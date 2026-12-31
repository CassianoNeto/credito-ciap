"""Domain service do rateio 1/48.

Concentra a aritmetica do cronograma de apropriacao: quantos meses se
passaram desde a aquisicao, em que ano de rateio o bem esta, qual e o
numero global da parcela e quanto do credito ainda esta em aberto.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from domain.constantes import CEM_CENTAVOS, MESES_POR_ANO, TOTAL_PARCELAS_CIAP
from domain.value_objects.competencia import Competencia
from domain.value_objects.parcela_ciap import ParcelaCiap


class CalcularRateio:
    """Posicao de um bem no cronograma de rateio 1/48.

    A regra do projeto expressa a parcela como
    `n = floor((meses_decorridos - 1) / 12) + 1`. Essa formula identifica o
    **ano de rateio** (1..4, doze parcelas por ano). O numero global da
    parcela no intervalo 1..48 deriva dela:

        `numero = (ano_de_rateio - 1) * 12 + ((meses_decorridos - 1) % 12) + 1`
    """

    def meses_decorridos(self, data_aquisicao: date, competencia: Competencia) -> int:
        """Meses decorridos desde a aquisicao ate a competencia (minimo 1)."""
        return Competencia.de_data(data_aquisicao).meses_ate(competencia) + 1

    def ano_rateio(self, meses_decorridos: int) -> int:
        """Ano de rateio (1..4) em que o bem esta."""
        return (meses_decorridos - 1) // MESES_POR_ANO + 1

    def numero_parcela(self, meses_decorridos: int) -> int:
        """Numero global da parcela (1..48) que vence na competencia dada."""
        ano = self.ano_rateio(meses_decorridos)
        return (ano - 1) * MESES_POR_ANO + ((meses_decorridos - 1) % MESES_POR_ANO) + 1

    def meses_restantes(self, meses_decorridos: int) -> int:
        """Meses que faltam para completar as 48 parcelas."""
        return max(0, TOTAL_PARCELAS_CIAP - meses_decorridos)

    def saldo_remanescente(
        self,
        *,
        credito_base: Decimal,
        parcelas: tuple[ParcelaCiap, ...],
        competencia: Competencia,
    ) -> Decimal:
        """Credito do bem que ainda esta em aberto na competencia.

        As parcelas vencidas **antes** da competencia ja foram apropriadas;
        a que venceria na propria competencia continua em aberto - e ela que
        o estorno da baixa alcança.
        """
        apropriado = sum(
            (parcela.valor for parcela in parcelas if parcela.competencia < competencia),
            start=Decimal("0.00"),
        )
        return (credito_base - apropriado).quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP)
