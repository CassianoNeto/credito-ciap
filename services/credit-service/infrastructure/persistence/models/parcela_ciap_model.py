"""Modelo ORM das parcelas de credito apropriadas.

Tabela `parcela_ciap` - uma linha por parcela apropriada em uma
competencia, por bem. A chave natural e
`(cnpj, competencia, cod_ind_bem, numero)`.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.persistence.models.base import Base
from infrastructure.persistence.types.decimal_exato import (
    ESCALA_MONETARIA,
    DecimalExato,
)


class ParcelaCiapModel(Base):
    """Persistencia de uma parcela de credito apropriada."""

    __tablename__ = "parcela_ciap"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    cnpj: Mapped[str] = mapped_column(String(14), nullable=False)
    competencia: Mapped[str] = mapped_column(String(7), nullable=False)
    cod_ind_bem: Mapped[str] = mapped_column(String(60), nullable=False)
    numero: Mapped[int] = mapped_column(Integer, nullable=False)

    valor: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)

    __table_args__ = (
        Index(
            "ux_parcela_ciap_natural",
            "cnpj",
            "competencia",
            "cod_ind_bem",
            "numero",
            unique=True,
        ),
        # Extrato de parcelas por periodo.
        Index("ix_parcela_ciap_competencia", "cnpj", "competencia"),
    )


__all__ = ["ParcelaCiapModel"]
