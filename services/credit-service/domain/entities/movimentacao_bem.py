"""Entidade de movimentacao de bem no Bloco G (registro G125)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from domain.value_objects.competencia import Competencia
from domain.value_objects.tipo_movimentacao import TipoMovimentacaoCiap


@dataclass(frozen=True, slots=True)
class MovimentacaoBem:
    """Movimentacao de um bem ou componente do imobilizado.

    `valor_icms` e o ICMS da operacao propria declarado no G125, que e a
    base do credito gerado pelo bem.
    """

    cod_ind_bem: str
    tipo: TipoMovimentacaoCiap
    data: date
    competencia: Competencia
    valor_icms: Decimal
