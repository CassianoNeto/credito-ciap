"""Modelo ORM do saldo de CIAP apurado por competencia.

Tabela `saldo_ciap` - uma linha por (cnpj, competencia). A chave natural
e `(cnpj, competencia)`: reprocessar a mesma competencia faz upsert, nunca
duplica (regra 01 - idempotencia).
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Boolean, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.persistence.models.base import Base
from infrastructure.persistence.types.decimal_exato import (
    ESCALA_MONETARIA,
    DecimalExato,
)


class SaldoCiapModel(Base):
    """Persistencia do saldo de credito apurado na competencia."""

    __tablename__ = "saldo_ciap"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    cnpj: Mapped[str] = mapped_column(String(14), nullable=False)
    competencia: Mapped[str] = mapped_column(String(7), nullable=False)

    saldo_anterior: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)
    entradas: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)
    estornos: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)
    perdas: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)
    saldo_final: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)

    total_parcelas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    limite_apropriacao: Mapped[Decimal | None] = mapped_column(
        DecimalExato(ESCALA_MONETARIA), nullable=True
    )
    excedeu_limite: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    __table_args__ = (
        # Consulta de saldo por competencia.
        Index("ux_saldo_ciap_cnpj_competencia", "cnpj", "competencia", unique=True),
    )


__all__ = ["SaldoCiapModel"]
