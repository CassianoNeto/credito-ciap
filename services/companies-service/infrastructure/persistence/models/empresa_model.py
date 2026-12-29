"""Modelo ORM da empresa (tabela `empresas`).

O modelo vive em `infrastructure`. O dominio nunca importa SQLAlchemy.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import Date, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base declarativa do SQLAlchemy 2."""


class EmpresaModel(Base):
    """Persistencia da entidade de dominio `Empresa`."""

    __tablename__ = "empresas"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    cnpj: Mapped[str] = mapped_column(String(14), unique=True, index=True, nullable=False)
    razao_social: Mapped[str] = mapped_column(String(200), nullable=False)
    nome_fantasia: Mapped[str | None] = mapped_column(String(200))
    inscricao_estadual: Mapped[str | None] = mapped_column(String(20))
    uf: Mapped[str] = mapped_column(String(2), index=True, nullable=False)
    municipio: Mapped[str] = mapped_column(String(120), nullable=False)
    regime_tributario: Mapped[str] = mapped_column(String(10), index=True, nullable=False)
    situacao: Mapped[str] = mapped_column(String(10), index=True, nullable=False)
    contador_responsavel: Mapped[str | None] = mapped_column(String(150))
    data_abertura: Mapped[date | None] = mapped_column(Date)
    criada_em: Mapped[date] = mapped_column(Date, nullable=False)
    atualizada_em: Mapped[date] = mapped_column(Date, nullable=False)
