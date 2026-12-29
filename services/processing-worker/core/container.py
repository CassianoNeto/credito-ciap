"""Container de dependencias do processing-worker (composicao na borda)."""

from __future__ import annotations

from dataclasses import dataclass

from redis.asyncio import Redis

from application.use_cases.processar_empresa import ProcessarEmpresaUseCase
from core.config import Configuracoes
from infrastructure.adapters.executor_etapa_vazio import ExecutorEtapaVazio
from infrastructure.adapters.relogio_sistema import RelogioSistema
from infrastructure.locks.redis_lock_adapter import RedisLockCnpj
from infrastructure.message_bus.redis_pubsub_adapter import RedisPublicadorProgresso
from infrastructure.persistence.sqlite_status_repository import SqliteStatusRepository
from infrastructure.queue.redis_stream_adapter import RedisFilaTrabalho


@dataclass(slots=True)
class Container:
    """Dependencias do worker."""

    redis: Redis
    fila: RedisFilaTrabalho
    lock: RedisLockCnpj
    repositorio: SqliteStatusRepository
    publicador: RedisPublicadorProgresso
    executor: ExecutorEtapaVazio
    processar_empresa: ProcessarEmpresaUseCase

    async def encerrar(self) -> None:
        """Libera os recursos (Redis e conexoes SQLite)."""
        await self.repositorio.encerrar()
        await self.redis.aclose()


def construir_container(config: Configuracoes) -> Container:
    """Monta o container com as implementacoes concretas."""
    redis = Redis.from_url(config.redis_url, decode_responses=True)
    fila = RedisFilaTrabalho(
        redis,
        stream=config.stream_jobs,
        grupo=config.grupo_consumidores,
        consumidor=config.consumidor,
    )
    lock = RedisLockCnpj(redis, ttl_segundos=config.lock_ttl_segundos)
    repositorio = SqliteStatusRepository(config.data_dir)
    publicador = RedisPublicadorProgresso(redis, canal=config.canal_progresso)
    executor = ExecutorEtapaVazio()
    relogio = RelogioSistema()

    return Container(
        redis=redis,
        fila=fila,
        lock=lock,
        repositorio=repositorio,
        publicador=publicador,
        executor=executor,
        processar_empresa=ProcessarEmpresaUseCase(
            lock=lock,
            repositorio=repositorio,
            publicador=publicador,
            executor=executor,
            relogio=relogio,
        ),
    )
