"""Fabrica de sessao e configuracao do banco do ingestion-service.

Aplica os PRAGMAs obrigatorios do projeto a **cada** conexao:
WAL, foreign_keys, synchronous=NORMAL e busy_timeout.

Quando migrarmos para PostgreSQL, os PRAGMAs sao simplesmente ignorados
(sao statements SQLite) - sem erro, sem mudanca no codigo de dominio.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

logger = logging.getLogger(__name__)

PRAGMAS_SQLITE = (
    "PRAGMA journal_mode=WAL",
    "PRAGMA synchronous=NORMAL",
    "PRAGMA foreign_keys=ON",
    "PRAGMA busy_timeout=30000",
    "PRAGMA temp_store=MEMORY",
    "PRAGMA cache_size=-64000",
)


def criar_engine(url: str, *, echo: bool = False) -> AsyncEngine:
    """Cria o engine assincrono aplicando os PRAGMAs do SQLite."""
    engine = create_async_engine(url, echo=echo, future=True)

    if url.startswith("sqlite"):

        @event.listens_for(engine.sync_engine, "connect")
        def _aplicar_pragmas(dbapi_connection: object, _record: object) -> None:
            cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
            try:
                for pragma in PRAGMAS_SQLITE:
                    cursor.execute(pragma)
            finally:
                cursor.close()

    return engine


def criar_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Cria a fabrica de sessoes do servico."""
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


@asynccontextmanager
async def sessao_scope(factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[AsyncSession]:
    """Sessao transacional: commit em sucesso, rollback em falha."""
    async with factory() as sessao:
        try:
            yield sessao
            await sessao.commit()
        except Exception:
            await sessao.rollback()
            raise
