"""Modelo ORM do lote de XMLs (tabelas `lotes_xml` e `lote_xml_itens`).

Cada lote agrega N arquivos XML do mesmo `cnpj` + `competencia`.
A ordem dos arquivos no manifesto e relevante para a idempotencia.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.persistence.models.base import Base


class LoteXmlModel(Base):
    """Persistencia da entidade de dominio `LoteXml`."""

    __tablename__ = "lotes_xml"
    __table_args__ = (
        UniqueConstraint(
            "cnpj",
            "competencia",
            "idempotency_key",
            name="uq_lotes_xml_idempotencia",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    cnpj: Mapped[str] = mapped_column(String(14), nullable=False)
    competencia: Mapped[str] = mapped_column(String(7), nullable=False)
    quantidade: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class LoteXmlItemModel(Base):
    """Relacao N para N entre lote e arquivos, com ordem preservada."""

    __tablename__ = "lote_xml_itens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lote_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("lotes_xml.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    arquivo_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("arquivos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    posicao: Mapped[int] = mapped_column(Integer, nullable=False)
