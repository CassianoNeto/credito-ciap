"""Testes do caso de uso `EncaminharRequisicaoUseCase`."""

from __future__ import annotations

import pytest

from application.dto.proxy_dto import Destino, EncaminharRequisicaoComando
from application.use_cases.encaminhar_requisicao import EncaminharRequisicaoUseCase
from domain.value_objects.identidade import Identidade
from infrastructure.adapters.gerador_uuid import GeradorUuid
from tests.conftest import ProxyFalso

pytestmark = pytest.mark.integration


@pytest.fixture
def caso_de_uso(proxy: ProxyFalso) -> EncaminharRequisicaoUseCase:
    """Caso de uso com o proxy em memoria."""
    return EncaminharRequisicaoUseCase(proxy, GeradorUuid())


def _comando(
    *,
    cabecalhos: dict[str, str] | None = None,
    identidade: Identidade | None = None,
    caminho: str = "12345678000195",
) -> EncaminharRequisicaoComando:
    """Monta um comando de encaminhamento."""
    return EncaminharRequisicaoComando(
        destino=Destino("/api/v1/empresas", "http://companies-service:8000"),
        metodo="GET",
        caminho=caminho,
        cabecalhos=cabecalhos or {},
        identidade=identidade,
    )


async def test_deve_preservar_o_prefixo_publico_no_repasse(
    caso_de_uso: EncaminharRequisicaoUseCase, proxy: ProxyFalso
) -> None:
    await caso_de_uso.execute(_comando())

    requisicao = proxy.requisicoes[0]
    assert requisicao.url == "http://companies-service:8000/api/v1/empresas/12345678000195"


async def test_deve_remover_o_cabecalho_de_autorizacao_do_cliente(
    caso_de_uso: EncaminharRequisicaoUseCase, proxy: ProxyFalso
) -> None:
    await caso_de_uso.execute(_comando(cabecalhos={"authorization": "Bearer segredo"}))

    assert "authorization" not in proxy.requisicoes[0].cabecalhos


async def test_deve_descartar_o_escopo_forjado_pelo_cliente(
    caso_de_uso: EncaminharRequisicaoUseCase, proxy: ProxyFalso
) -> None:
    await caso_de_uso.execute(
        _comando(
            cabecalhos={"x-user-scope": "*", "x-user-id": "outro-usuario"},
            identidade=Identidade(
                usuario_id="usuario-1",
                papeis=frozenset({"CONTADOR"}),
                escopo_cnpjs=("12345678000195",),
            ),
        )
    )

    cabecalhos = proxy.requisicoes[0].cabecalhos
    assert cabecalhos["X-User-Scope"] == "12345678000195"
    assert cabecalhos["X-User-Id"] == "usuario-1"


async def test_deve_preservar_o_trace_id_enviado_pelo_cliente(
    caso_de_uso: EncaminharRequisicaoUseCase, proxy: ProxyFalso
) -> None:
    await caso_de_uso.execute(_comando(cabecalhos={"x-trace-id": "trace-123"}))

    assert proxy.requisicoes[0].cabecalhos["x-trace-id"] == "trace-123"


async def test_deve_gerar_o_trace_id_quando_ausente(
    caso_de_uso: EncaminharRequisicaoUseCase, proxy: ProxyFalso
) -> None:
    await caso_de_uso.execute(_comando())

    assert proxy.requisicoes[0].cabecalhos["x-trace-id"]
