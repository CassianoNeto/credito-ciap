"""Adapter HTTP do repasse ao servico a jusante.

Usa **um** `httpx.AsyncClient` (pool de conexoes) para todas as requisicoes
do processo. O `read` timeout e desligado porque o stream SSE permanece
aberto por tempo indeterminado; para respostas normais, o tempo maximo e
aplicado pelo caso de uso com `asyncio.wait_for`.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator

import httpx

from application.dto.proxy_dto import RequisicaoEncaminhada, RespostaEncaminhada
from domain.exceptions.autorizacao import DestinoIndisponivel, DestinoTimeout

logger = logging.getLogger(__name__)

CABECALHOS_RESPOSTA = ("content-type", "cache-control", "content-disposition", "x-trace-id")


class ProxyHttpAdapter:
    """Repassa requisicoes HTTP a um servico a jusante."""

    def __init__(self, cliente: httpx.AsyncClient, timeout_segundos: float) -> None:
        self._cliente = cliente
        self._timeout = timeout_segundos

    async def encaminhar(self, requisicao: RequisicaoEncaminhada) -> RespostaEncaminhada:
        """Envia a requisicao ao destino e devolve a resposta."""
        try:
            resposta = await self._cliente.send(
                self._cliente.build_request(
                    requisicao.metodo,
                    requisicao.url,
                    headers=requisicao.cabecalhos,
                    content=requisicao.corpo,
                    params=requisicao.query,
                ),
                stream=True,
            )
        except httpx.TimeoutException as exc:
            raise DestinoTimeout("Servico a jusante demorou demais para responder") from exc
        except httpx.HTTPError as exc:
            logger.warning("falha ao falar com o destino", extra={"url": requisicao.url})
            raise DestinoIndisponivel() from exc

        if _eh_streaming(resposta):
            return RespostaEncaminhada(
                status_code=resposta.status_code,
                cabecalhos=_cabecalhos_resposta(resposta),
                fluxo=_iterar_corpo(resposta),
            )

        return await self._ler_corpo(resposta)

    async def encerrar(self) -> None:
        """Fecha o pool de conexoes."""
        await self._cliente.aclose()

    async def _ler_corpo(self, resposta: httpx.Response) -> RespostaEncaminhada:
        """Le o corpo da resposta normal, respeitando o tempo maximo."""
        try:
            conteudo = await asyncio.wait_for(resposta.aread(), timeout=self._timeout)
        except TimeoutError as exc:
            raise DestinoTimeout("Servico a jusante demorou demais para responder") from exc
        finally:
            await resposta.aclose()

        return RespostaEncaminhada(
            status_code=resposta.status_code,
            cabecalhos=_cabecalhos_resposta(resposta),
            corpo=conteudo,
        )


async def _iterar_corpo(resposta: httpx.Response) -> AsyncIterator[bytes]:
    """Transmite o corpo da resposta em pedacos (SSE)."""
    try:
        async for pedaco in resposta.aiter_bytes():
            yield pedaco
    finally:
        await resposta.aclose()


def _cabecalhos_resposta(resposta: httpx.Response) -> dict[str, str]:
    """Seleciona os cabecalhos de resposta relevantes."""
    return {
        chave: valor
        for chave, valor in resposta.headers.items()
        if chave.lower() in CABECALHOS_RESPOSTA
    }


def _eh_streaming(resposta: httpx.Response) -> bool:
    """Informa se a resposta e um stream (SSE)."""
    return "text/event-stream" in resposta.headers.get("content-type", "")
