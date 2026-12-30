"""Container de injecao de dependencias do ingestion-service.

A composicao acontece **na borda**: e o unico lugar que conhece as
implementacoes concretas das ports.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import redis.asyncio as redis_asyncio

from application.use_cases.obter_arquivo import ObterArquivoUseCase, ObterLoteUseCase
from application.use_cases.registrar_arquivo import RegistrarArquivoUseCase
from application.use_cases.registrar_lote_xml import RegistrarLoteXmlUseCase
from core.config import Configuracoes
from infrastructure.adapters.fila_redis_adapter import RedisFilaPublicacao
from infrastructure.adapters.http_empresas import HttpValidadorEmpresa
from infrastructure.adapters.rate_limit_memoria import RateLimitMemoria
from infrastructure.adapters.relogio_ids import RelogioSistema, UuidGerador
from infrastructure.adapters.storage_minio_adapter import MinioArmazenamento
from infrastructure.persistence.repositories.sqlalchemy_arquivo_repository import (
    SqlAlchemyArquivoRepository,
)
from infrastructure.persistence.repositories.sqlalchemy_lote_repository import (
    SqlAlchemyLoteXmlRepository,
)
from infrastructure.persistence.session import criar_engine, criar_session_factory

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Container:
    """Reuniao das dependencias do servico, prontas para uso."""

    registrar_arquivo: RegistrarArquivoUseCase
    registrar_lote_xml: RegistrarLoteXmlUseCase
    obter_arquivo: ObterArquivoUseCase
    obter_lote: ObterLoteUseCase

    redis: redis_asyncio.Redis
    http_empresas: HttpValidadorEmpresa

    async def encerrar(self) -> None:
        """Libera os recursos de I/O ao desligar o servico."""
        try:
            await self.redis.aclose()
        except Exception:
            logger.exception("falha ao fechar cliente Redis")
        try:
            await self.http_empresas.fechar()
        except Exception:
            logger.exception("falha ao fechar cliente HTTP do companies-service")


def construir_container(
    configuracoes: Configuracoes,
    *,
    session_factory: object | None = None,
    redis_client: redis_asyncio.Redis | None = None,
) -> Container:
    """Monta o container a partir da configuracao do ambiente."""
    fabrica = session_factory or criar_session_factory(
        criar_engine(configuracoes.database_url, echo=configuracoes.database_echo)
    )

    repositorio_arquivo = SqlAlchemyArquivoRepository(fabrica)  # type: ignore[arg-type]
    repositorio_lote = SqlAlchemyLoteXmlRepository(fabrica)  # type: ignore[arg-type]
    relogio = RelogioSistema()
    gerador_id = UuidGerador()
    rate_limit = RateLimitMemoria(
        limite=configuracoes.rate_limit_arquivos_por_janela,
        janela_segundos=configuracoes.rate_limit_janela_segundos,
    )
    armazenamento = MinioArmazenamento(
        endpoint=configuracoes.minio_url,
        access_key=configuracoes.minio_access_key,
        secret_key=configuracoes.minio_secret_key,
        secure=configuracoes.minio_secure,
        prefixo_bucket=configuracoes.minio_prefixo_bucket,
    )
    redis = redis_client or redis_asyncio.from_url(
        configuracoes.redis_url, encoding="utf-8", decode_responses=True
    )
    fila = RedisFilaPublicacao(redis)
    http_empresas = HttpValidadorEmpresa(base_url=configuracoes.companies_service_url)

    return Container(
        registrar_arquivo=RegistrarArquivoUseCase(
            repositorio=repositorio_arquivo,
            armazenamento=armazenamento,
            fila=fila,
            validador_empresa=http_empresas,
            rate_limit=rate_limit,
            relogio=relogio,
            gerador_id=gerador_id,
        ),
        registrar_lote_xml=RegistrarLoteXmlUseCase(
            repositorio_arquivo=repositorio_arquivo,
            repositorio_lote=repositorio_lote,
            fila=fila,
            relogio=relogio,
            gerador_id=gerador_id,
        ),
        obter_arquivo=ObterArquivoUseCase(repositorio=repositorio_arquivo),
        obter_lote=ObterLoteUseCase(
            repositorio_lote=repositorio_lote,
            repositorio_arquivo=repositorio_arquivo,
        ),
        redis=redis,
        http_empresas=http_empresas,
    )
