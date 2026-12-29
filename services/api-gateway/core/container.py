"""Container de dependencias do api-gateway (composicao na borda).

Somente a borda conhece as implementacoes concretas. O `httpx.AsyncClient` e
criado **uma vez** por processo: o pool de conexoes e compartilhado por todas
as requisicoes.
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from application.use_cases.encaminhar_requisicao import EncaminharRequisicaoUseCase
from core.config import Configuracoes
from infrastructure.adapters.gerador_uuid import GeradorUuid
from infrastructure.adapters.proxy_http_adapter import ProxyHttpAdapter
from infrastructure.security.jwt_decoder import DecodificadorJwtHs256


@dataclass(slots=True)
class Container:
    """Dependencias do gateway."""

    cliente_http: httpx.AsyncClient
    proxy: ProxyHttpAdapter
    encaminhar_requisicao: EncaminharRequisicaoUseCase
    decodificador_token: DecodificadorJwtHs256
    gerador_id: GeradorUuid

    async def encerrar(self) -> None:
        """Libera os recursos de rede."""
        await self.proxy.encerrar()


def construir_container(config: Configuracoes) -> Container:
    """Monta o container com as implementacoes concretas."""
    cliente = httpx.AsyncClient(
        timeout=httpx.Timeout(
            timeout=config.timeout_proxy_segundos,
            connect=config.timeout_proxy_segundos,
            read=None,
            write=config.timeout_proxy_segundos,
            pool=config.timeout_proxy_segundos,
        ),
        limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
    )
    proxy = ProxyHttpAdapter(cliente, timeout_segundos=config.timeout_proxy_segundos)
    gerador = GeradorUuid()

    return Container(
        cliente_http=cliente,
        proxy=proxy,
        encaminhar_requisicao=EncaminharRequisicaoUseCase(proxy, gerador),
        decodificador_token=DecodificadorJwtHs256(
            chave=config.jwt_chave,
            algoritmo=config.jwt_algoritmo,
            emissor=config.jwt_emissor,
            audiencia=config.jwt_audiencia,
        ),
        gerador_id=gerador,
    )
