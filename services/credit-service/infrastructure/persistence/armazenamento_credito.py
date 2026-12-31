"""Resolver do banco do credit-service: um arquivo SQLite por CNPJ.

Mantem um engine por CNPJ em cache LRU simples. O cache existe para nao
abrir um engine novo a cada requisicao - com 400 empresas na carteira, o
numero de engines abertos precisa ter limite.
"""

from __future__ import annotations

import logging
from collections import OrderedDict
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncEngine

from infrastructure.persistence.models import Base
from infrastructure.persistence.session import criar_engine_para_arquivo

logger = logging.getLogger(__name__)


class ArmazenamentoCredito:
    """Resolve e cacheia o engine SQLite de cada CNPJ."""

    def __init__(self, diretorio_base: str | Path, capacidade: int = 32) -> None:
        self._diretorio_base = Path(diretorio_base)
        self._capacidade = max(1, capacidade)
        self._engines: OrderedDict[str, AsyncEngine] = OrderedDict()

    def caminho_arquivo(self, cnpj: str) -> str:
        """Caminho do arquivo SQLite `credito-{cnpj}.sqlite`."""
        return str(self._diretorio_base / f"credito-{cnpj}.sqlite")

    async def engine_para(self, cnpj: str) -> AsyncEngine:
        """Engine do CNPJ, criando-o (e seu schema) sob demanda."""
        engine = self._engines.get(cnpj)
        if engine is not None:
            self._engines.move_to_end(cnpj)
            return engine

        engine = criar_engine_para_arquivo(self.caminho_arquivo(cnpj))
        async with engine.begin() as conexao:
            await conexao.run_sync(Base.metadata.create_all)
        self._engines[cnpj] = engine
        await self._evictar_se_cheio()
        return engine

    async def _evictar_se_cheio(self) -> None:
        """Fecha o engine mais antigo quando o cache estoura a capacidade."""
        while len(self._engines) > self._capacidade:
            cnpj, engine = self._engines.popitem(last=False)
            await engine.dispose()
            logger.debug("engine descartado do cache", extra={"cnpj": cnpj})

    async def limpar(self) -> None:
        """Fecha todos os engines em cache (shutdown e testes)."""
        for engine in self._engines.values():
            await engine.dispose()
        self._engines.clear()


__all__ = ["ArmazenamentoCredito"]
