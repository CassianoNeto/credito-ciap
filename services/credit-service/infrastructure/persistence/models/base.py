"""Base declarativa do SQLAlchemy 2 para os modelos do credit-service."""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base central. `Base.metadata.create_all` cria todas as tabelas."""


__all__ = ["Base"]
