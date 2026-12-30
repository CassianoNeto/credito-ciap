"""Cache LRU de engines SQLite por CNPJ.

Cada CNPJ tem seu proprio arquivo SQLite (regra do Spec 02). Como abrir
um engine e caro (cria pool de conexoes, aloca memoria, configura PRAGMAs),
mantemos um cache LRU de engines abertos. Quando o limite e excedido, o
engine menos recentemente usado e descartado (`dispose`).

O cache e **seguro em async** (single-thread asyncio: a operacao de
adicionar/mover no OrderedDict acontece dentro do mesmo loop, sem risco
de race condition real - na pratica, todas as operacoes sao await-ponto
a ponto).

A funcao `lock_por_cnpj` e fornecida pelo worker (regra do projeto:
"lock por CNPJ" - 1 escritor por arquivo). Este modulo nao a conhece;
o `cache_lru_engines` apenas gerencia o ciclo de vida dos engines.
"""

from __future__ import annotations

import logging
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncEngine

from infrastructure.persistence.session import criar_engine_para_arquivo

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ParametrosCacheSped:
    """Parametros do cache LRU de engines."""

    diretorio_base: Path
    """Diretorio onde ficarao os arquivos SQLite (um por CNPJ)."""

    capacidade: int = 32
    """Numero maximo de engines em cache. Ao exceder, o LRU e descartado."""


class CacheLruEnginesSped:
    """Cache LRU de AsyncEngine, indexado por CNPJ.

    - `obter(cnpj)`: devolve o engine do CNPJ, criando-o sob demanda.
    - `descartar(cnpj)`: fecha o engine do CNPJ e remove do cache.
    - `limpar()`: fecha todos os engines (shutdown / teste).
    """

    def __init__(self, parametros: ParametrosCacheSped) -> None:
        self._parametros = parametros
        self._cache: OrderedDict[str, AsyncEngine] = OrderedDict()

    @property
    def capacidade(self) -> int:
        return self._parametros.capacidade

    def caminho_arquivo(self, cnpj: str) -> Path:
        """Resolve o caminho do arquivo SQLite de um CNPJ."""
        return self._parametros.diretorio_base / f"sped-{cnpj}.sqlite"

    async def obter(self, cnpj: str) -> AsyncEngine:
        """Devolve o engine do CNPJ, criando-o sob demanda.

        - Se ja existir no cache: move para o final (LRU touch).
        - Se nao existir: cria novo e adiciona no final.
        - Se exceder a capacidade: descarta o menos recente.
        """
        if cnpj in self._cache:
            self._cache.move_to_end(cnpj)
            return self._cache[cnpj]

        caminho = self.caminho_arquivo(cnpj)
        engine = criar_engine_para_arquivo(caminho)
        self._cache[cnpj] = engine

        if len(self._cache) > self._parametros.capacidade:
            cnpj_vitima, engine_vitima = self._cache.popitem(last=False)
            await engine_vitima.dispose()
            logger.info(
                "engine SQLite descartado do cache LRU",
                extra={"cnpj_vitima": cnpj_vitima, "capacidade": self._parametros.capacidade},
            )

        logger.debug(
            "engine SQLite criado sob demanda",
            extra={"cnpj": cnpj, "caminho": str(caminho)},
        )
        return engine

    async def descartar(self, cnpj: str) -> bool:
        """Fecha o engine do CNPJ e remove do cache. Devolve True se existia."""
        engine = self._cache.pop(cnpj, None)
        if engine is None:
            return False
        await engine.dispose()
        logger.debug("engine SQLite descartado", extra={"cnpj": cnpj})
        return True

    async def limpar(self) -> None:
        """Fecha todos os engines em cache."""
        for cnpj, engine in list(self._cache.items()):
            await engine.dispose()
            logger.debug("engine SQLite descartado no shutdown", extra={"cnpj": cnpj})
        self._cache.clear()

    def tamanho(self) -> int:
        """Informa o numero de engines atualmente em cache."""
        return len(self._cache)


__all__ = ["CacheLruEnginesSped", "ParametrosCacheSped"]
