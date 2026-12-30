"""Adapters do sped-service (implementacoes dos ports de `application/ports/`)."""

from infrastructure.adapters.relogio_e_ids import RelogioSistema, UuidGerador
from infrastructure.adapters.sqlite_armazenamento_sped import SqliteArmazenamentoSped

__all__ = ["RelogioSistema", "SqliteArmazenamentoSped", "UuidGerador"]
