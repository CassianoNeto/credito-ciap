"""Rotas de repasse do gateway.

Cada rota publica (prefixo) e encaminhada ao servico dono do recurso. O
prefixo e **preservado**: o destino expoe a mesma rota publica.

A rota aplica:
- autenticacao (JWT) e autorizacao (RBAC por perfil) — o gateway e o unico
  ponto que valida token;
- propagacao da identidade por cabecalhos (`X-User-Id`, `X-User-Roles`,
  `X-User-Scope`);
- repasse de SSE sem buffering.

> Nota de implementacao: as dependencias sao referenciadas por nome **no nivel
> do modulo** (`IdentidadeDep` / `IdentidadeOpcionalDep`). Com
> `from __future__ import annotations`, o FastAPI avalia as anotacoes no escopo
> do modulo; uma dependencia escolhida por *closure* nao seria resolvivel e a
> rota cairia em parametro de query.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse

from application.dto.proxy_dto import Destino, EncaminharRequisicaoComando
from application.use_cases.encaminhar_requisicao import EncaminharRequisicaoUseCase
from domain.exceptions.autorizacao import TokenInvalido
from domain.value_objects.identidade import Identidade
from interfaces.http.dependencies import (
    EncaminharRequisicaoDep,
    IdentidadeDep,
    IdentidadeOpcionalDep,
)

logger = logging.getLogger(__name__)

METODOS_ESCRITA = frozenset({"POST", "PUT", "PATCH", "DELETE"})
METODOS_PROXY = ("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")


@dataclass(frozen=True, slots=True)
class RotaProxy:
    """Rota publica do gateway e o destino correspondente."""

    destino: Destino
    papeis_leitura: tuple[str, ...]
    papeis_escrita: tuple[str, ...]
    publica: bool = False

    def papeis_da_rota(self, metodo: str) -> tuple[str, ...]:
        """Papeis exigidos pelo metodo HTTP da requisicao."""
        if metodo in METODOS_ESCRITA:
            return self.papeis_escrita
        return self.papeis_leitura


def criar_router_proxy(rota: RotaProxy) -> APIRouter:
    """Cria o router que encaminha as rotas de um prefixo publico."""
    if rota.publica:
        return _criar_router_publico(rota)
    return _criar_router_protegido(rota)


def _criar_router_protegido(rota: RotaProxy) -> APIRouter:
    """Router com autenticacao obrigatoria."""
    router = APIRouter(prefix=rota.destino.prefixo)

    @router.api_route("", methods=list(METODOS_PROXY), include_in_schema=False)
    async def encaminhar_raiz(
        request: Request,
        caso_de_uso: EncaminharRequisicaoDep,
        identidade: IdentidadeDep,
    ) -> Response:
        """Encaminha a requisicao sem sufixo de caminho."""
        return await _responder("", request, caso_de_uso, rota, identidade)

    @router.api_route("/{caminho:path}", methods=list(METODOS_PROXY), include_in_schema=False)
    async def encaminhar(
        caminho: str,
        request: Request,
        caso_de_uso: EncaminharRequisicaoDep,
        identidade: IdentidadeDep,
    ) -> Response:
        """Encaminha a requisicao ao destino, propagando a identidade."""
        return await _responder(caminho, request, caso_de_uso, rota, identidade)

    return router


def _criar_router_publico(rota: RotaProxy) -> APIRouter:
    """Router sem autenticacao (emissao de token)."""
    router = APIRouter(prefix=rota.destino.prefixo)

    @router.api_route("", methods=list(METODOS_PROXY), include_in_schema=False)
    async def encaminhar_raiz(
        request: Request,
        caso_de_uso: EncaminharRequisicaoDep,
        identidade: IdentidadeOpcionalDep,
    ) -> Response:
        """Encaminha a requisicao sem sufixo de caminho."""
        return await _responder("", request, caso_de_uso, rota, identidade)

    @router.api_route("/{caminho:path}", methods=list(METODOS_PROXY), include_in_schema=False)
    async def encaminhar(
        caminho: str,
        request: Request,
        caso_de_uso: EncaminharRequisicaoDep,
        identidade: IdentidadeOpcionalDep,
    ) -> Response:
        """Encaminha a requisicao ao destino."""
        return await _responder(caminho, request, caso_de_uso, rota, identidade)

    return router


async def _responder(
    caminho: str,
    request: Request,
    caso_de_uso: EncaminharRequisicaoUseCase,
    rota: RotaProxy,
    identidade: Identidade | None,
) -> Response:
    """Aplica o RBAC, encaminha a requisicao e traduz a resposta."""
    _autorizar(rota, request.method, identidade)

    comando = EncaminharRequisicaoComando(
        destino=rota.destino,
        metodo=request.method,
        caminho=caminho,
        cabecalhos=dict(request.headers),
        query=dict(request.query_params),
        corpo=await request.body(),
        identidade=identidade,
    )
    resposta = await caso_de_uso.execute(comando)

    if resposta.eh_stream:
        return StreamingResponse(
            resposta.fluxo,  # type: ignore[arg-type]
            status_code=resposta.status_code,
            headers=resposta.cabecalhos,
        )

    return Response(
        content=resposta.corpo,
        status_code=resposta.status_code,
        headers=resposta.cabecalhos,
    )


def _autorizar(rota: RotaProxy, metodo: str, identidade: Identidade | None) -> None:
    """Aplica o RBAC da rota. Rotas publicas passam sem verificacao."""
    if rota.publica:
        return
    if identidade is None:
        raise TokenInvalido("Token ausente")
    identidade.exige_papeis(*rota.papeis_da_rota(metodo))
