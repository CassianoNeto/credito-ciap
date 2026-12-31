"""Entidade de bem do imobilizado, com o credito de ICMS que ele gera."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from domain.constantes import CEM_CENTAVOS
from domain.value_objects.indice_participacao import IndiceParticipacao


@dataclass(frozen=True, slots=True)
class BemImobilizado:
    """Bem individualizado do ativo imobilizado (controle patrimonial).

    `valor_total` vem do cadastro 0300 e `valor_icms` do ICMS da operacao
    propria declarado no G125 - e com eles que o indice de participacao e
    calculado.
    """

    cod_ind_bem: str
    valor_total: Decimal
    valor_icms: Decimal
    data_aquisicao: date
    indice: IndiceParticipacao

    @property
    def credito_base(self) -> Decimal:
        """Credito bruto gerado pelo bem: `vl_icms_bem x indice_participacao`.

        E este o valor dividido nas 48 parcelas do rateio 1/48.
        """
        bruto = self.valor_icms * self.indice.valor
        return bruto.quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP)
