"""Repositorio do status de processamento — **um arquivo SQLite por CNPJ**.

Cada CNPJ tem o proprio banco: elimina contencao de escrita por construcao
(um unico worker por empresa, por causa do lock por CNPJ).

Os PRAGMAs sao executados como **string crua** no cursor `aiosqlite`:
`TextClause` do SQLAlchemy nao e aceito por `execute()`.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import aiosqlite
from contracts.eventos.processamento import EtapaProcessamento, StatusProcessamento

from domain.entities.status_empresa import StatusEmpresa

logger = logging.getLogger(__name__)

_PRAGMAS = (
    "PRAGMA journal_mode = WAL;",
    "PRAGMA synchronous = NORMAL;",
    "PRAGMA foreign_keys = ON;",
    "PRAGMA busy_timeout = 30000;",
    "PRAGMA temp_store = MEMORY;",
    "PRAGMA cache_size = -64000;",
)

_CRIAR_TABELA = """
CREATE TABLE IF NOT EXISTS status_empresa (
    cnpj TEXT PRIMARY KEY,
    competencia TEXT,
    etapa TEXT NOT NULL,
    status TEXT NOT NULL,
    versao INTEGER NOT NULL,
    percentual TEXT NOT NULL,
    itens_total INTEGER,
    itens_processados INTEGER,
    divergencias INTEGER,
    idempotency_key TEXT,
    mensagem TEXT,
    erro_texto TEXT,
    atualizado_em TEXT NOT NULL
)
"""


class SqliteStatusRepository:
    """Persiste o status do processamento, um arquivo por CNPJ."""

    def __init__(self, diretorio_base: Path) -> None:
        self._diretorio = diretorio_base
        self._conexoes: dict[str, aiosqlite.Connection] = {}

    async def obter(self, cnpj: str) -> StatusEmpresa | None:
        """Le o status da empresa, ou `None` se ainda nao existe."""
        conexao = await self._conexao(cnpj)
        async with conexao.execute(
            "SELECT * FROM status_empresa WHERE cnpj = ?", (cnpj,)
        ) as cursor:
            linha = await cursor.fetchone()
        if linha is None:
            return None
        return self._para_entidade(linha)

    async def salvar(self, status: StatusEmpresa) -> None:
        """Grava o status (upsert por CNPJ)."""
        conexao = await self._conexao(status.cnpj)
        await conexao.execute(
            """
            INSERT INTO status_empresa (
                cnpj, competencia, etapa, status, versao, percentual,
                itens_total, itens_processados, divergencias, idempotency_key,
                mensagem, erro_texto, atualizado_em
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(cnpj) DO UPDATE SET
                competencia = excluded.competencia,
                etapa = excluded.etapa,
                status = excluded.status,
                versao = excluded.versao,
                percentual = excluded.percentual,
                itens_total = excluded.itens_total,
                itens_processados = excluded.itens_processados,
                divergencias = excluded.divergencias,
                idempotency_key = excluded.idempotency_key,
                mensagem = excluded.mensagem,
                erro_texto = excluded.erro_texto,
                atualizado_em = excluded.atualizado_em
            """,
            (
                status.cnpj,
                status.competencia,
                status.etapa.value,
                status.status.value,
                status.versao,
                str(status.percentual),
                status.itens_total,
                status.itens_processados,
                status.divergencias,
                status.idempotency_key,
                status.mensagem,
                status.erro_texto,
                status.atualizado_em.isoformat(),
            ),
        )
        await conexao.commit()

    async def encerrar(self) -> None:
        """Fecha as conexoes abertas."""
        for conexao in self._conexoes.values():
            await conexao.close()
        self._conexoes.clear()

    async def _conexao(self, cnpj: str) -> aiosqlite.Connection:
        """Devolve (criando se preciso) a conexao do CNPJ."""
        conexao = self._conexoes.get(cnpj)
        if conexao is not None:
            return conexao

        pasta = self._diretorio / cnpj
        pasta.mkdir(parents=True, exist_ok=True)
        conexao = await aiosqlite.connect(pasta / "status.sqlite")
        for pragma in _PRAGMAS:
            await conexao.execute(pragma)
        await conexao.execute(_CRIAR_TABELA)
        await conexao.commit()
        self._conexoes[cnpj] = conexao
        return conexao

    def _para_entidade(self, linha: Sequence[object]) -> StatusEmpresa:
        """Converte a linha do banco na entidade de dominio."""
        return StatusEmpresa(
            cnpj=str(linha[0]),
            competencia=str(linha[1]) if linha[1] is not None else None,
            etapa=EtapaProcessamento(str(linha[2])),
            status=StatusProcessamento(str(linha[3])),
            versao=int(str(linha[4])),
            percentual=Decimal(str(linha[5])),
            itens_total=int(str(linha[6])) if linha[6] is not None else None,
            itens_processados=int(str(linha[7])) if linha[7] is not None else None,
            divergencias=int(str(linha[8])) if linha[8] is not None else None,
            idempotency_key=str(linha[9]) if linha[9] is not None else None,
            mensagem=str(linha[10]) if linha[10] is not None else None,
            erro_texto=str(linha[11]) if linha[11] is not None else None,
            atualizado_em=datetime.fromisoformat(str(linha[12])),
        )
