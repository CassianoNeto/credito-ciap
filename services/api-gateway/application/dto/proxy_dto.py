"""DTOs do encaminhamento HTTP (camada de aplicacao).

Objetos **puros**: descrevem a requisicao e a resposta que atravessam o
gateway. Nao carregam objetos de HTTP nem de rede.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from domain.value_objects.identidade import Identidade


@dataclass(frozen=True, slots=True)
class Destino:
    """Servico a jusante e o prefixo publico que o alcanca.

    O prefixo e **preservado** no repasse: o servico de destino expoe a mesma
    rota publica (ex.: `/api/v1/empresas`).
    """

    prefixo: str
    url_base: str

    def url_de(self, caminho: str) -> str:
        """Monta a URL final do destino."""
        sufixo = caminho.strip("/")
        base = self.url_base.rstrip("/")
        if not sufixo:
            return f"{base}{self.prefixo}"
        return f"{base}{self.prefixo}/{sufixo}"


@dataclass(frozen=True, slots=True)
class RequisicaoEncaminhada:
    """Requisicao pronta para ser enviada ao destino."""

    metodo: str
    url: str
    cabecalhos: dict[str, str] = field(default_factory=dict)
    query: dict[str, str] = field(default_factory=dict)
    corpo: bytes = b""


@dataclass(frozen=True, slots=True)
class RespostaEncaminhada:
    """Resposta do destino.

    Quando `fluxo` esta preenchido, a resposta e um stream (SSE) e o corpo
    nao foi materializado.
    """

    status_code: int
    cabecalhos: dict[str, str] = field(default_factory=dict)
    corpo: bytes = b""
    fluxo: AsyncIterator[bytes] | None = None

    @property
    def eh_stream(self) -> bool:
        """Informa se a resposta deve ser transmitida em streaming."""
        return self.fluxo is not None


@dataclass(frozen=True, slots=True)
class EncaminharRequisicaoComando:
    """Pedido de encaminhamento: o que o cliente pediu e quem ele e."""

    destino: Destino
    metodo: str
    caminho: str
    cabecalhos: dict[str, str] = field(default_factory=dict)
    query: dict[str, str] = field(default_factory=dict)
    corpo: bytes = b""
    identidade: Identidade | None = None
