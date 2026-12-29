"""Caso de uso: encaminhar uma requisicao ao servico dono do recurso.

Responsabilidades (e apenas elas):
- preservar o **prefixo publico** da rota no repasse;
- remover cabecalhos que o cliente nao pode forjar (identidade, `authorization`)
  e cabecalhos hop-by-hop;
- injetar a identidade resolvida (`X-User-Id`, `X-User-Roles`, `X-User-Scope`);
- garantir um `X-Trace-Id` para correlacionar a requisicao com os logs.
"""

from __future__ import annotations

from application.dto.proxy_dto import (
    EncaminharRequisicaoComando,
    RequisicaoEncaminhada,
    RespostaEncaminhada,
)
from application.ports.gerador_id import GeradorId
from application.ports.proxy_destino import ProxyDestino
from domain.value_objects.identidade import CABECALHO_ESCOPO, CABECALHO_PAPEIS, CABECALHO_USUARIO

CABECALHOS_REMOVIDOS = frozenset(
    {
        # Hop-by-hop: validos apenas para uma unica conexao.
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailer",
        "transfer-encoding",
        "upgrade",
        # Recalculados pelo cliente HTTP.
        "host",
        "content-length",
        # `httpx` trata a descompressao; repassar causaria `content-length` divergente.
        "accept-encoding",
        # O token NAO e repassado: a validacao e exclusiva do gateway.
        "authorization",
        # Identidade: o cliente nao pode forjar o proprio escopo.
        CABECALHO_USUARIO.lower(),
        CABECALHO_PAPEIS.lower(),
        CABECALHO_ESCOPO.lower(),
    }
)


class EncaminharRequisicaoUseCase:
    """Encaminha a requisicao ao destino, com a identidade do usuario."""

    def __init__(self, proxy: ProxyDestino, gerador_id: GeradorId) -> None:
        self._proxy = proxy
        self._gerador_id = gerador_id

    async def execute(self, comando: EncaminharRequisicaoComando) -> RespostaEncaminhada:
        """Executa o encaminhamento e devolve a resposta do destino."""
        return await self._proxy.encaminhar(self._montar_requisicao(comando))

    def _montar_requisicao(self, comando: EncaminharRequisicaoComando) -> RequisicaoEncaminhada:
        """Monta a requisicao final (URL, cabecalhos e corpo)."""
        cabecalhos = self._sanear_cabecalhos(comando.cabecalhos)
        if comando.identidade is not None:
            cabecalhos.update(comando.identidade.cabecalhos)
        cabecalhos.setdefault("x-trace-id", self._gerador_id.novo())

        return RequisicaoEncaminhada(
            metodo=comando.metodo,
            url=comando.destino.url_de(comando.caminho),
            cabecalhos=cabecalhos,
            query=dict(comando.query),
            corpo=comando.corpo,
        )

    def _sanear_cabecalhos(self, cabecalhos: dict[str, str]) -> dict[str, str]:
        """Remove cabecalhos hop-by-hop e os que o cliente nao pode forjar."""
        return {
            chave: valor
            for chave, valor in cabecalhos.items()
            if chave.lower() not in CABECALHOS_REMOVIDOS
        }
