"""Container de injecao de dependencias do credit-service.

A composicao acontece **na borda**: e o unico lugar que conhece as
implementacoes concretas das ports. Os casos de uso recebem dependencias
via construtor (regra da Clean Architecture).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

from application.use_cases.apurar_ciap import ApurarCiapUseCase
from core.config import Configuracoes
from infrastructure.adapters.http_fonte_sped import HttpFonteMovimentacoesSped
from infrastructure.persistence.armazenamento_credito import ArmazenamentoCredito
from infrastructure.persistence.repositories.sqlalchemy_apuracao_ciap_repository import (
    SqlAlchemyApuracaoCiapRepository,
)
from infrastructure.persistence.repositories.sqlalchemy_parametros_tributarios_repository import (
    SqlAlchemyParametrosTributariosRepository,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Container:
    """Reuniao das dependencias do servico, prontas para uso.

    Os casos de uso sao campos publicos para que as rotas HTTP os recebam
    via `Depends` (ver `interfaces/http/dependencies.py`).
    """

    armazenamento: ArmazenamentoCredito
    repositorio_apuracao: SqlAlchemyApuracaoCiapRepository
    repositorio_parametros: SqlAlchemyParametrosTributariosRepository
    apurar_ciap: ApurarCiapUseCase
    cliente_http: httpx.AsyncClient

    async def inicializar(self) -> None:
        """Cria o schema do catalogo de parametros tributarios.

        Os arquivos por CNPJ criam o proprio schema sob demanda, quando o
        engine do CNPJ e aberto.
        """
        await self.repositorio_parametros.inicializar()

    async def encerrar(self) -> None:
        """Libera os recursos de I/O ao desligar o servico."""
        await self.cliente_http.aclose()
        await self.armazenamento.limpar()
        await self.repositorio_parametros.encerrar()


def construir_container(configuracoes: Configuracoes) -> Container:
    """Monta o container a partir da configuracao do ambiente."""
    armazenamento = ArmazenamentoCredito(
        diretorio_base=configuracoes.diretorio_dados_credito,
        capacidade=configuracoes.cache_engines_maximo,
    )
    repositorio_apuracao = SqlAlchemyApuracaoCiapRepository(armazenamento)
    repositorio_parametros = SqlAlchemyParametrosTributariosRepository(
        configuracoes.caminho_catalogo_parametros
    )

    cliente_http = httpx.AsyncClient(
        base_url=configuracoes.url_sped_service,
        timeout=configuracoes.timeout_http_sped,
    )
    fonte_sped = HttpFonteMovimentacoesSped(cliente_http, configuracoes.url_sped_service)

    return Container(
        armazenamento=armazenamento,
        repositorio_apuracao=repositorio_apuracao,
        repositorio_parametros=repositorio_parametros,
        apurar_ciap=ApurarCiapUseCase(
            fonte_sped=fonte_sped,
            parametros=repositorio_parametros,
            repositorio=repositorio_apuracao,
        ),
        cliente_http=cliente_http,
    )


__all__ = ["Container", "construir_container"]
