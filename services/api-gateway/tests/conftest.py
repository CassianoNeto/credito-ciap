"""Fixtures compartilhadas dos testes do api-gateway."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import jwt
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from application.dto.proxy_dto import RequisicaoEncaminhada, RespostaEncaminhada
from application.use_cases.encaminhar_requisicao import EncaminharRequisicaoUseCase
from core.config import Configuracoes
from infrastructure.adapters.gerador_uuid import GeradorUuid

CHAVE = "chave-de-teste-do-gateway"
EMISSOR = "http://localhost:8000/auth-service"
AUDIENCIA = "credito-ciap"


class ProxyFalso:
    """Port `ProxyDestino` em memoria: registra o que foi encaminhado."""

    def __init__(self) -> None:
        self.requisicoes: list[RequisicaoEncaminhada] = []
        self.resposta = RespostaEncaminhada(
            status_code=200,
            cabecalhos={"content-type": "application/json"},
            corpo=b'{"ok": true}',
        )

    async def encaminhar(self, requisicao: RequisicaoEncaminhada) -> RespostaEncaminhada:
        """Registra a requisicao e devolve a resposta predefinida."""
        self.requisicoes.append(requisicao)
        return self.resposta

    async def encerrar(self) -> None:
        """Nao ha recursos a liberar."""
        return None


def gerar_token(
    *,
    papeis: tuple[str, ...] = ("CONTADOR",),
    carteira: list[str] | None = None,
    expirado: bool = False,
) -> str:
    """Gera um JWT de teste com as claims esperadas pelo gateway."""
    agora = datetime.now(UTC)
    payload: dict[str, object] = {
        "sub": "usuario-1",
        "iss": EMISSOR,
        "aud": AUDIENCIA,
        "exp": agora - timedelta(minutes=1) if expirado else agora + timedelta(hours=1),
        "roles": list(papeis),
    }
    if carteira is not None:
        payload["carteira"] = carteira
    return jwt.encode(payload, CHAVE, algorithm="HS256")


@pytest.fixture
def proxy() -> ProxyFalso:
    """Proxy em memoria que registra as requisicoes encaminhadas."""
    return ProxyFalso()


@pytest_asyncio.fixture
async def client(proxy: ProxyFalso) -> AsyncIterator[AsyncClient]:
    """Cliente HTTP sobre o gateway, com o proxy substituido pelo fake."""
    from main import criar_app

    configuracoes = Configuracoes(
        jwt_chave=CHAVE,
        jwt_emissor=EMISSOR,
        jwt_audiencia=AUDIENCIA,
        log_nivel="WARNING",
    )
    app = criar_app(configuracoes)
    app.state.container.encaminhar_requisicao = EncaminharRequisicaoUseCase(proxy, GeradorUuid())

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://teste") as http:
        yield http

    await app.state.container.cliente_http.aclose()
