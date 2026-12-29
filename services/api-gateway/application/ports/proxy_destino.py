"""Port de encaminhamento HTTP para os servicos a jusante."""

from __future__ import annotations

from typing import Protocol

from application.dto.proxy_dto import RequisicaoEncaminhada, RespostaEncaminhada


class ProxyDestino(Protocol):
    """Encaminha uma requisicao a um servico a jusante e devolve a resposta.

    Suporta resposta normal (JSON) e **Server-Sent Events** (streaming).
    """

    async def encaminhar(self, requisicao: RequisicaoEncaminhada) -> RespostaEncaminhada:
        """Repassa a requisicao e devolve a resposta do destino."""
        ...

    async def encerrar(self) -> None:
        """Libera os recursos (pool de conexoes) do adapter."""
        ...
