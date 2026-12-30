"""Adapter de `RateLimit` em memoria (janela deslizante por CNPJ).

Implementacao simples: para cada CNPJ, mantem um deque de timestamps
dos uploads registrados. `permitido` consulta o tamanho da janela.

Limitacao: processo-unico. Quando o ingestion rodar com mais de uma
instancia, migrar para Redis com chave `rl:ingestao:{cnpj}` e TTL.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable

from domain.services.limites_upload import (
    ARQUIVOS_POR_JANELA_POR_CNPJ,
    JANELA_RATE_LIMIT_SEGUNDOS,
)


class RateLimitMemoria:
    """Rate limit em memoria com janela deslizante por CNPJ."""

    def __init__(
        self,
        *,
        limite: int = ARQUIVOS_POR_JANELA_POR_CNPJ,
        janela_segundos: int = JANELA_RATE_LIMIT_SEGUNDOS,
        relogio: Callable[[], float] | None = None,
    ) -> None:
        self._limite = limite
        self._janela = janela_segundos
        self._janelas: dict[str, deque[float]] = {}
        self._relogio: Callable[[], float] = relogio if relogio is not None else time.monotonic

    async def permitido(self, cnpj: str) -> bool:
        """Informa se o proximo upload esta dentro do limite."""
        agora = self._agora()
        self._limpar_expirados(cnpj, agora)
        return len(self._janelas.setdefault(cnpj, deque())) < self._limite

    async def registrar(self, cnpj: str) -> None:
        """Registra um upload para o CNPJ."""
        agora = self._agora()
        self._limpar_expirados(cnpj, agora)
        self._janelas.setdefault(cnpj, deque()).append(agora)

    def _limpar_expirados(self, cnpj: str, agora: float) -> None:
        janela = self._janelas.get(cnpj)
        if not janela:
            return
        corte = agora - self._janela
        while janela and janela[0] < corte:
            janela.popleft()

    def _agora(self) -> float:
        return self._relogio()
