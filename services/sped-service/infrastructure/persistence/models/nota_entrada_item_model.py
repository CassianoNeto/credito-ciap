"""Modelo ORM do registro C170 (item da nota fiscal).

Tabela `nota_entrada_item` - N linhas por (cnpj, competencia, chave_nfe, num_item).

Layout oficial Guia Pratico EFD ICMS/IPI 3.2.4:
|01|REG|02=NUM_ITEM|03=COD_PROD|04=NCM|05=CFOP|06=UNID|
|07=QTD|08=VL_ITEM|09=VL_DESC|10=IND_MOV|11=CST_ICMS|12=CFOP|
...

Aqui persistimos apenas os campos minimos para o matching SPED x XML:
numero do item, codigo do produto, NCM, CFOP, quantidade, valor do item
e valor de ICMS. Os outros campos (CST_ICMS, ALIQ_ICMS, etc.) serao
adicionados em specs futuras.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.persistence.models.base import Base
from infrastructure.persistence.types.decimal_exato import (
    ESCALA_MONETARIA,
    ESCALA_QUANTIDADE,
    DecimalExato,
)


class NotaEntradaItemModel(Base):
    """Persistencia do registro C170 (item de nota fiscal de entrada)."""

    __tablename__ = "nota_entrada_item"

    cnpj: Mapped[str] = mapped_column(String(14), primary_key=True)
    competencia: Mapped[str] = mapped_column(String(7), primary_key=True)
    chave_nfe: Mapped[str] = mapped_column(String(44), primary_key=True)
    num_item: Mapped[int] = mapped_column(Integer, primary_key=True)

    cod_prod: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    ncm: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    cfop: Mapped[str] = mapped_column(String(4), nullable=False, index=True)
    qtd: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_QUANTIDADE), nullable=False)
    vl_item: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)
    vl_icms: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)

    __table_args__ = (
        # Indice por NCM/CFOP para acelerar cruzamento SPED x XML.
        Index("ix_nota_entrada_item_ncm_cfop", "cnpj", "ncm", "cfop"),
    )


__all__ = ["NotaEntradaItemModel"]
