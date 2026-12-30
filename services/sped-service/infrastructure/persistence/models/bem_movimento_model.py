"""Modelo ORM do registro G125 (movimentacao do bem).

Tabela `bem_movimento` - N linhas por (cnpj, competencia).

Layout oficial Guia Pratico EFD ICMS/IPI 3.2.4:
|01|REG|02=COD_IND_BEM|03=DT_MOV|04=TIPO_MOV|
|05=VL_IMOB_ICMS_OP|06=VL_IMOB_ICMS_ST|07=VL_IMOB_ICMS_FRT|
|08=VL_IMOB_ICMS_DIF|09=NUM_PARC|10=VL_PARC_PASS|

Persiste os 4 valores de ICMS (operacao propria, ST, frete, diferencial
de aliquota) para que o credit-service realize a apuracao 1/48 e o
estorno proporcional ao indice de participacao.

A chave primaria e um `id` autoincrement: o mesmo bem pode ter varios
movimentos na mesma competencia (IM e BA no mesmo dia, por exemplo), e o
layout nao traz um identificador de linha. A idempotencia do
reprocessamento e garantida pelo port `limpar_competencia`.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.persistence.models.base import Base
from infrastructure.persistence.types.decimal_exato import (
    ESCALA_MONETARIA,
    DecimalExato,
)


class BemMovimentoModel(Base):
    """Persistencia do registro G125 (movimentacao do bem)."""

    __tablename__ = "bem_movimento"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    cnpj: Mapped[str] = mapped_column(String(14), nullable=False)
    competencia: Mapped[str] = mapped_column(String(7), nullable=False)

    cod_ind_bem: Mapped[str] = mapped_column(String(60), nullable=False)
    dt_mov: Mapped[date] = mapped_column(Date, nullable=False)
    tipo_mov: Mapped[str] = mapped_column(String(2), nullable=False)
    vl_imob_icms_op: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)
    vl_imob_icms_st: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)
    vl_imob_icms_frt: Mapped[Decimal] = mapped_column(
        DecimalExato(ESCALA_MONETARIA), nullable=False
    )
    vl_imob_icms_dif: Mapped[Decimal] = mapped_column(
        DecimalExato(ESCALA_MONETARIA), nullable=False
    )
    num_parc: Mapped[int | None] = mapped_column(Integer)
    vl_parc_pass: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)

    __table_args__ = (
        # Apuracao 1/48 por bem (credit-service).
        Index("ix_bem_movimento_bem", "cnpj", "cod_ind_bem"),
        # Baixas do periodo (estorno proporcional).
        Index("ix_bem_movimento_competencia", "cnpj", "competencia", "tipo_mov"),
    )


__all__ = ["BemMovimentoModel"]
