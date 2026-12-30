"""Modelo ORM do registro C100 (nota fiscal - documento).

Tabela `nota_entrada` - 1 linha por (cnpj, competencia, chave_nfe).

Layout oficial Guia Pratico EFD ICMS/IPI 3.2.4:
|01|REG|02=IND_OPER|03=IND_EMIT|04=COD_PART|05=COD_MOD|06=COD_SIT|
|07=SER|08=NUM_DOC|09=CHV_NFE|10=DT_DOC|11=DT_E_S|12=VL_DOC|
|13=IND_PGTO|14=VL_DESC|15=VL_ABAT_NT|16=VL_MERC|

Quando a chave_nfe e vazia (COD_SIT=05 - numeracao inutilizada), usamos
um identificador sintetico (concatenacao de num_doc + serie + CNPJ do
participante) para manter a chave primaria consistente.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.persistence.models.base import Base
from infrastructure.persistence.types.decimal_exato import (
    ESCALA_MONETARIA,
    DecimalExato,
)


class NotaEntradaModel(Base):
    """Persistencia do registro C100 (documento - nota fiscal)."""

    __tablename__ = "nota_entrada"

    cnpj: Mapped[str] = mapped_column(String(14), primary_key=True)
    competencia: Mapped[str] = mapped_column(String(7), primary_key=True)
    # Chave de 44 digitos; quando vazia (COD_SIT=05) o repositorio gera
    # uma chave sintetica deterministica ("SYNTH-<hash>") para manter a
    # chave primaria consistente e a idempotencia do upsert.
    chave_nfe: Mapped[str] = mapped_column(String(44), primary_key=True)

    ind_oper: Mapped[str] = mapped_column(String(1), nullable=False)
    ind_emit: Mapped[str] = mapped_column(String(1), nullable=False)
    cod_part: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    cod_mod: Mapped[str] = mapped_column(String(2), nullable=False)
    cod_sit: Mapped[str] = mapped_column(String(2), nullable=False)
    ser: Mapped[str | None] = mapped_column(String(3))
    num_doc: Mapped[str] = mapped_column(String(9), nullable=False)
    dt_doc: Mapped[date] = mapped_column(Date, nullable=False)
    dt_e_s: Mapped[date | None] = mapped_column(Date)
    vl_doc: Mapped[Decimal] = mapped_column(DecimalExato(ESCALA_MONETARIA), nullable=False)
    ind_pgto: Mapped[str] = mapped_column(String(1), nullable=False)
    vl_desc: Mapped[Decimal] = mapped_column(
        DecimalExato(ESCALA_MONETARIA), nullable=False, default=Decimal("0")
    )
    vl_abat_nt: Mapped[Decimal] = mapped_column(
        DecimalExato(ESCALA_MONETARIA), nullable=False, default=Decimal("0")
    )
    vl_merc: Mapped[Decimal] = mapped_column(
        DecimalExato(ESCALA_MONETARIA), nullable=False, default=Decimal("0")
    )


__all__ = ["NotaEntradaModel"]
