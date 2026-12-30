"""Adapter SQLite do port `ArmazenamentoSped`.

Resolve o caminho do arquivo SQLite por CNPJ e gerencia o ciclo de vida
dos engines via `CacheLruEnginesSped`. **Nao** conhece SQLAlchemy alem
do que o cache precisa - o restante da persistencia fica no repositorio.
"""

from __future__ import annotations

import logging

from application.ports.repositorio import ArmazenamentoSped
from infrastructure.persistence.cache_lru_engines import CacheLruEnginesSped

logger = logging.getLogger(__name__)


class SqliteArmazenamentoSped(ArmazenamentoSped):
    """Adapter que resolve caminho e gerencia o cache LRU de engines.

    O cache e exposto via propriedade `cache` para que o repositorio
    possa abrir sessoes a partir do engine cacheado.
    """

    def __init__(self, cache: CacheLruEnginesSped) -> None:
        self._cache = cache

    def caminho_arquivo(self, cnpj: str) -> str:
        """Devolve o caminho do arquivo SQLite `sped-{cnpj}.sqlite`."""
        return str(self._cache.caminho_arquivo(cnpj))

    @property
    def cache(self) -> CacheLruEnginesSped:
        """Acesso ao cache LRU de engines (usado pelo repositorio)."""
        return self._cache

    async def limpar_cache(self) -> None:
        """Fecha todos os engines em cache (usado em testes e shutdown)."""
        await self._cache.limpar()


__all__ = ["CacheLruEnginesSped", "SqliteArmazenamentoSped"]
