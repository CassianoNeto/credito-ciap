"""Container de injecao de dependencias do sped-service.

A composicao acontece **na borda**: e o unico lugar que conhece as
implementacoes concretas das ports. Os casos de uso recebem dependencias
via construtor (regra da Clean Architecture).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from application.ports.repositorio import BuscadorBytesArquivo
from application.use_cases.obter_bens_cnpj import ObterBensCnpjUseCase
from application.use_cases.parsear_arquivo_sped import ParsearArquivoSpedUseCase
from core.config import Configuracoes
from infrastructure.adapters.relogio_e_ids import RelogioSistema, UuidGerador
from infrastructure.adapters.sqlite_armazenamento_sped import SqliteArmazenamentoSped
from infrastructure.adapters.storage_sped_minio import MinioStorageSped
from infrastructure.persistence.cache_lru_engines import (
    CacheLruEnginesSped,
    ParametrosCacheSped,
)
from infrastructure.persistence.repositories.sqlalchemy_registros_sped_repository import (
    SqlAlchemyRegistrosSpedRepository,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Container:
    """Reuniao das dependencias do servico, prontas para uso.

    Os casos de uso sao campos publicos para que as rotas HTTP os recebam
    via `Depends` (ver `interfaces/http/dependencies.py`).
    """

    cache_engines: CacheLruEnginesSped
    armazenamento_sped: SqliteArmazenamentoSped
    buscador_bytes_arquivo: BuscadorBytesArquivo
    repositorio: SqlAlchemyRegistrosSpedRepository
    parsear_arquivo: ParsearArquivoSpedUseCase
    obter_bens: ObterBensCnpjUseCase

    async def encerrar(self) -> None:
        """Libera os recursos de I/O ao desligar o servico."""
        try:
            await self.armazenamento_sped.limpar_cache()
        except Exception:
            logger.exception("falha ao fechar cache LRU de engines")


def construir_container(
    configuracoes: Configuracoes,
    *,
    buscador: BuscadorBytesArquivo | None = None,
) -> Container:
    """Monta o container a partir da configuracao do ambiente.

    `buscador` permite injetar um buscador pronto (usado pelos testes de
    integracao, com fake em memoria), sem acoplar o container ao MinIO.
    """
    parametros_cache = ParametrosCacheSped(
        diretorio_base=Path(configuracoes.diretorio_dados_sped),
        capacidade=configuracoes.cache_engines_maximo,
    )
    cache_engines = CacheLruEnginesSped(parametros_cache)
    armazenamento_sped = SqliteArmazenamentoSped(cache_engines)
    repositorio = SqlAlchemyRegistrosSpedRepository(armazenamento_sped, RelogioSistema())

    buscador_bytes: BuscadorBytesArquivo = buscador or MinioStorageSped(
        endpoint=configuracoes.minio_url,
        access_key=configuracoes.minio_access_key,
        secret_key=configuracoes.minio_secret_key,
        secure=configuracoes.minio_secure,
        prefixo_bucket=configuracoes.minio_prefixo_bucket,
    )

    relogio = RelogioSistema()
    gerador_id = UuidGerador()

    return Container(
        cache_engines=cache_engines,
        armazenamento_sped=armazenamento_sped,
        buscador_bytes_arquivo=buscador_bytes,
        repositorio=repositorio,
        parsear_arquivo=ParsearArquivoSpedUseCase(
            repositorio=repositorio,
            relogio=relogio,
            gerador_id=gerador_id,
        ),
        obter_bens=ObterBensCnpjUseCase(repositorio=repositorio),
    )
