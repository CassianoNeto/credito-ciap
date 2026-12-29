"""Lock distribuido por CNPJ (Redis).

Usa `SET chave NX PX ttl`: apenas um worker por empresa. A liberacao e a
renovacao sao condicionais ao token do dono (script Lua), para que um worker
que perdeu o lock nao derrube o do outro.
"""

from __future__ import annotations

import logging
from uuid import uuid4

from redis.asyncio import Redis

logger = logging.getLogger(__name__)

PREFIXO_CHAVE = "lock:cnpj:"

_RENOVAR_LUA = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('pexpire', KEYS[1], ARGV[2])
end
return 0
"""

_LIBERAR_LUA = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""


class RedisLockCnpj:
    """Lock por CNPJ com TTL renovavel."""

    def __init__(self, redis: Redis, *, ttl_segundos: int = 1800) -> None:
        self._redis = redis
        self._ttl_ms = ttl_segundos * 1000
        self._tokens: dict[str, str] = {}

    async def adquirir(self, cnpj: str) -> bool:
        """Tenta adquirir o lock do CNPJ."""
        token = uuid4().hex
        adquirido = await self._redis.set(f"{PREFIXO_CHAVE}{cnpj}", token, nx=True, px=self._ttl_ms)
        if not adquirido:
            return False
        self._tokens[cnpj] = token
        return True

    async def renovar(self, cnpj: str) -> bool:
        """Renova o TTL do lock (heartbeat do job longo)."""
        token = self._tokens.get(cnpj)
        if token is None:
            return False
        renovou = await self._redis.eval(
            _RENOVAR_LUA, 1, f"{PREFIXO_CHAVE}{cnpj}", token, self._ttl_ms
        )
        return bool(renovou)

    async def liberar(self, cnpj: str) -> None:
        """Libera o lock, se ainda for de posse."""
        token = self._tokens.pop(cnpj, None)
        if token is None:
            return
        await self._redis.eval(_LIBERAR_LUA, 1, f"{PREFIXO_CHAVE}{cnpj}", token)
