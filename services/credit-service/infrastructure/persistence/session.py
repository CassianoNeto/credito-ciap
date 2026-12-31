"""Fabrica de sessao e configuracao do banco do credit-service.

Aplica os PRAGMAs obrigatorios do projeto a **cada** conexao: WAL,
foreign_keys, synchronous=NORMAL, busy_timeout, temp_store=MEMORY.

O credit-service usa **um arquivo SQLite por CNPJ**: um arquivo por CNPJ
elimina contencao de escrita entre empresas e mantem o volume de 400
empresas dentro do limite de memoria do worker.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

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


def criar_engine_para_arquivo(caminho_arquivo: str | Path) -> AsyncEngine:
    """Cria engine assincrono para um arquivo SQLite, com PRAGMAs aplicados.

    Diretorios pai sao criados automaticamente.
    """
    caminho = Path(caminho_arquivo)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    url = f"sqlite+aiosqlite:///{caminho}"

    engine = create_async_engine(url, echo=False, future=True)

    @event.listens_for(engine.sync_engine, "connect")
    def _aplicar_pragmas(dbapi_connection: object, _record: object) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        try:
            for pragma in PRAGMAS_SQLITE:
                cursor.execute(pragma)
        finally:
            cursor.close()

    logger.debug("engine SQLite criado", extra={"caminho": str(caminho)})
    return engine


def criar_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Cria a fabrica de sessoes para um engine."""
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


@asynccontextmanager
async def sessao_scope(
    factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """Sessao transacional: commit em sucesso, rollback em falha."""
    async with factory() as sessao:
        try:
            yield sessao
            await sessao.commit()
        except Exception:
            await sessao.rollback()
            raise


__all__ = [
    "criar_engine_para_arquivo",
    "criar_session_factory",
    "sessao_scope",
]
