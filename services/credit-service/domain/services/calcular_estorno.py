"""Domain service do estorno proporcional na baixa do bem.

Regra do projeto (regra 02, secao 4):

    `estorno_na_baixa = saldo_credito x indice_participacao x (meses_restantes / 48)`

com duas ressalvas explicitas da propria regra:

* indice de participacao **zero** (bem integralizado / nao tributado) -> o
  estorno e **total**;
* saida por perecimento (`PE`) tambem estorna **total** o saldo remanescente.

O `saldo_credito` da formula e o **saldo remanescente** do bem na
competencia da saida: o credito que ainda nao foi apropiado e nunca mais
sera, porque o bem saiu do imobilizado. A parcela que venceria na propria
competencia da saida ainda esta em aberto e por isso e alcancada pelo
estorno.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from domain.constantes import CEM_CENTAVOS, TOTAL_PARCELAS_CIAP
from domain.value_objects.indice_participacao import IndiceParticipacao


class CalcularEstornoBaixa:
    """Calcula o estorno do credito do bem na saida (BA, AT, PE, OT)."""

    def calcular(
        self,
        *,
        saldo_remanescente: Decimal,
        indice: IndiceParticipacao,
        meses_restantes: int,
        estorno_total: bool,
    ) -> Decimal:
        """Devolve o valor estornado na competencia da saida.

        Competencia sem saldo remanescente devolve zero - sem erro: nao ha
        o que estornar, mas o evento continua registrado (regra 02).
        """
        if saldo_remanescente <= 0:
            return Decimal("0.00")
        if estorno_total or indice.eh_zero:
            return saldo_remanescente.quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP)

        fracao_meses = Decimal(meses_restantes) / Decimal(TOTAL_PARCELAS_CIAP)
        estorno = saldo_remanescente * indice.valor * fracao_meses
        return estorno.quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP)
