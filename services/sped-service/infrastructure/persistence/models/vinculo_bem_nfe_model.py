"""Modelo ORM do registro G130 (vinculacao bem <-> documento fiscal).

Tabela `vinculo_bem_nfe` - 1 linha por (cnpj, competencia, chave_nfe, cod_item).

O registro G130 liga um bem (cod_ind_bem) a um documento fiscal (chave_nfe).
Usado pelo matching-service para cruzar com XML e detectar imobilizado
omitido no SPED.
"""

from __future__ import annotations

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.persistence.models.base import Base


class VinculoBemNfeModel(Base):
    """Persistencia do registro G130 (vinculacao bem <-> NF-e)."""

    __tablename__ = "vinculo_bem_nfe"

    cnpj: Mapped[str] = mapped_column(String(14), primary_key=True)
    competencia: Mapped[str] = mapped_column(String(7), primary_key=True)
    chave_nfe: Mapped[str] = mapped_column(String(44), primary_key=True)
    cod_item: Mapped[str] = mapped_column(String(60), primary_key=True)

    __table_args__ = (
        # Indice por chave_nfe (consulta por NF-e no matching-service).
        Index("ix_vinculo_bem_nfe_chave", "cnpj", "chave_nfe"),
    )


__all__ = ["VinculoBemNfeModel"]
