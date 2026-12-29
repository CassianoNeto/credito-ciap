"""Modelo ORM do usuario (tabela `usuarios`).

O modelo vive em `infrastructure`. O dominio nunca importa SQLAlchemy.
"""

from __future__ import annotations

from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base declarativa do SQLAlchemy 2."""


class UsuarioModel(Base):
    """Persistencia da entidade de dominio `Usuario`."""

    __tablename__ = "usuarios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    usuario: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    nome: Mapped[str] = mapped_column(String(150), nullable=False)
    hash_senha: Mapped[str] = mapped_column(Text, nullable=False)
    papeis: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    carteira_cnpjs: Mapped[str | None] = mapped_column(Text)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
