"""Modelo ORM do registro 0300 (cadastro de bens do imobilizado).

Tabela `bem_cadastro` - 1 linha por (cnpj, cod_item).

O registro 0300 cadastra um bem ou componente do ativo imobilizado.
A existencia do bem e **permanente** (nao depende da competencia), mas
e persistido por CNPJ para manter o isolamento entre empresas.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.persistence.models.base import Base
from infrastructure.persistence.types.decimal_exato import (
    ESCALA_MONETARIA,
    DecimalExato,
)


class BemCadastroModel(Base):
    """Persistencia do registro 0300 (catalogo de bens)."""

    __tablename__ = "bem_cadastro"

    # Chave primaria natural.
    cnpj: Mapped[str] = mapped_column(String(14), primary_key=True)
    cod_item: Mapped[str] = mapped_column(String(60), primary_key=True)

    descr_item: Mapped[str] = mapped_column(String(500), nullable=False)
    tip_item: Mapped[str] = mapped_column(String(2), nullable=False)
    ncm: Mapped[str | None] = mapped_column(String(8))
    class_item: Mapped[str | None] = mapped_column(String(20))
    vl_item: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)


__all__ = ["BemCadastroModel"]
