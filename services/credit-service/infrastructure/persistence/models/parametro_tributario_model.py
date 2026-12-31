"""Modelo ORM dos parametros tributarios versionados.

Tabela `parametro_tributario` - uma linha por (tipo, uf, regime, vigencia).

Os parametros tributarios **nao sao constantes no codigo** (regra 02):
sao linhas versionadas, com vigencia e fundamento legal. A ausencia do
parametro e erro explicito, nunca um zero silencioso.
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


class ParametroTributarioModel(Base):
    """Persistencia de um parametro tributario com vigencia."""

    __tablename__ = "parametro_tributario"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    tipo: Mapped[str] = mapped_column(String(60), nullable=False)
    uf: Mapped[str] = mapped_column(String(2), nullable=False)
    regime: Mapped[str] = mapped_column(String(20), nullable=False)

    valor: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)
    meses_apropriacao: Mapped[int] = mapped_column(Integer, nullable=False, default=48)

    vigencia_inicio: Mapped[date] = mapped_column(Date, nullable=False)
    vigencia_fim: Mapped[date | None] = mapped_column(Date, nullable=True)

    fundamento_legal: Mapped[str] = mapped_column(String(255), nullable=False)

    __table_args__ = (
        Index(
            "ux_parametro_tributario_natural",
            "tipo",
            "uf",
            "regime",
            "vigencia_inicio",
            unique=True,
        ),
    )


__all__ = ["ParametroTributarioModel"]
