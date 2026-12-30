"""Repositorios do sped-service (implementacoes dos ports de `application/ports/`)."""

from infrastructure.persistence.repositories.sqlalchemy_registros_sped_repository import (
    SqlAlchemyRegistrosSpedRepository,
)

__all__ = ["SqlAlchemyRegistrosSpedRepository"]
