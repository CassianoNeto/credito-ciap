"""Modelo ORM do registro 0305 (componentes do bem).

Tabela `bem_componente` - N linhas por bem (0305 vem logo apos o 0300).

Cada registro 0305 lista um componente (sub-bem) de um bem cadastrado
em 0300. A chave primaria e (cnpj, cod_item, cod_item_comp) - assume-se
que cada componente aparece apenas uma vez por bem.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.persistence.models.base import Base
from infrastructure.persistence.types.decimal_exato import (
    ESCALA_QUANTIDADE,
    DecimalExato,
)


class BemComponenteModel(Base):
    """Persistencia do registro 0305 (componentes do bem)."""

    __tablename__ = "bem_componente"

    cnpj: Mapped[str] = mapped_column(String(14), primary_key=True)
    cod_item: Mapped[str] = mapped_column(String(60), primary_key=True)
    cod_item_comp: Mapped[str] = mapped_column(String(60), primary_key=True)

    qt_comp: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_QUANTIDADE), nullable=False)


__all__ = ["BemComponenteModel"]
