"""Modelo ORM do registro G110 (saldo CIAP do periodo).

Tabela `ciap_saldo` - N linhas por (cnpj, competencia).

O registro G110 carrega o saldo do CIAP no periodo e os coeficientes de
creditamento. Pode haver varios G110 por competencia (um por coeficiente
PIS/COFINS).

A chave primaria e um `id` autoincrement: o layout EFD nao garante um
identificador natural entre G110 do mesmo arquivo (a chave real seria
`vl_bc_tot + vl_icms + cod_pis + cod_cofins`, que pode repetir em
competencias diferentes). A idempotencia do reprocessamento e
garantida pelo port `limpar_competencia`, que apaga a competencia antes
do novo insert.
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


class CiapSaldoModel(Base):
    """Persistencia do registro G110 (saldo CIAP do periodo)."""

    __tablename__ = "ciap_saldo"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    cnpj: Mapped[str] = mapped_column(String(14), nullable=False)
    competencia: Mapped[str] = mapped_column(String(7), nullable=False)

    vl_bc_tot: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)
    vl_icms: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)
    cod_pis: Mapped[str] = mapped_column(String(2), nullable=False)
    cod_cofins: Mapped[str] = mapped_column(String(2), nullable=False)

    __table_args__ = (
        # Consulta de saldo por competencia (credit-service).
        Index("ix_ciap_saldo_competencia", "cnpj", "competencia"),
    )


__all__ = ["CiapSaldoModel"]
