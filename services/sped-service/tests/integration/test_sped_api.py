"""Testes de integracao da API HTTP do sped-service.

Cobrem:
* Traducao de HTTP <-> caso de uso (parser + persistencia).
* Traducao de erros de dominio para status HTTP (handlers globais).
* Isolamento entre CNPJs.
* Idempotencia no reprocessamento.
"""

from __future__ import annotations

import pytest
from contracts.common.erros import ErroResponse
from httpx import AsyncClient

from tests.conftest import CNPJ_TESTE, COMPETENCIA_TESTE
from tests.factories.cnpj_factory import cnpj_de_indice
from tests.unit.application.fakes import BuscadorBytesArquivoFake

pytestmark = pytest.mark.integration

# Outro CNPJ **valido** para teste de divergencia
OUTRO_CNPJ = cnpj_de_indice(2)

CHAVE_VALIDA = "35240112345678000195550010000001231000000127"

CONTEUDO_SPED = "\r\n".join(
    [
        f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|",
        "|0300|BEM001|NOBREAK APC 3000VA|03|85044090||1850.00|",
        "|G110|10000.00|1800.00|01|01|",
        "|G125|BEM001|20260315|IM|333.00|0|0|0|001|333.00|",
        f"|G130|{CHAVE_VALIDA}|BEM001|",
        (
            "|C100|0|0|FORN001|55|00|1|12345|"
            f"{CHAVE_VALIDA}|20260310|20260310|1850.00|0|0|0|1850.00|"
        ),
        "|C170|1|PROD001|85044090|1551|1.000|1850.00|333.00|",
    ]
)

ARQUIVO_ID = "arq-12345"
STORAGE_KEY = "2026-03/SPED_FISCAL/abc123.txt"


def _payload(competencia: str = COMPETENCIA_TESTE, cnpj: str = CNPJ_TESTE) -> dict[str, str]:
    """Monta o body do POST /arquivos/{arquivo_id}/processar."""
    return {
        "cnpj": cnpj,
        "competencia": competencia,
        "storage_key": STORAGE_KEY,
        "trace_id": "trace-teste",
    }


async def test_deve_processar_arquivo_e_persistir_no_sqlite(
    client: AsyncClient,
    buscador_fake: BuscadorBytesArquivoFake,
) -> None:
    """O endpoint deve baixar do storage, parsear e gravar no SQLite do CNPJ."""
    # Arrange
    buscador_fake.pre_cadastrar(CNPJ_TESTE, STORAGE_KEY, (CONTEUDO_SPED + "\r\n").encode("ascii"))

    # Act
    resposta = await client.post(f"/api/v1/sped/arquivos/{ARQUIVO_ID}/processar", json=_payload())

    # Assert
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["arquivo_id"] == ARQUIVO_ID
    assert corpo["cnpj"] == CNPJ_TESTE
    assert corpo["competencia"] == COMPETENCIA_TESTE
    assert corpo["itens_total"] == 7
    assert corpo["itens_processados"] == 7
    assert corpo["erros"] == []
    assert corpo["mensagem"] == "Arquivo SPED processado"

    # Verifica que gravou no banco do CNPJ via endpoint de consulta
    consulta = await client.get(
        f"/api/v1/sped/{CNPJ_TESTE}/bens",
        params={"competencia": COMPETENCIA_TESTE},
    )
    assert consulta.status_code == 200
    corpo_consulta = consulta.json()
    assert len(corpo_consulta["bens_cadastro"]) == 1
    assert corpo_consulta["bens_cadastro"][0]["cod_ind_bem"] == "BEM001"


async def test_deve_devolver_404_quando_storage_key_nao_existe(
    client: AsyncClient,
) -> None:
    """Storage sem o arquivo cadastrado -> 404 ARQUIVO_SPED_NAO_ENCONTRADO."""
    # Arrange (buscador vazio)

    # Act
    resposta = await client.post(f"/api/v1/sped/arquivos/{ARQUIVO_ID}/processar", json=_payload())

    # Assert
    assert resposta.status_code == 404
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "ARQUIVO_SPED_NAO_ENCONTRADO"


async def test_deve_devolver_422_para_cnpj_invalido(
    client: AsyncClient,
) -> None:
    """CNPJ com DV invalido -> 422 CNPJ_INVALIDO."""
    resposta = await client.post(
        f"/api/v1/sped/arquivos/{ARQUIVO_ID}/processar",
        json=_payload(cnpj="12345678000100"),  # DV errado
    )
    assert resposta.status_code == 422
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "CNPJ_INVALIDO"


async def test_deve_devolver_422_para_competencia_invalida(
    client: AsyncClient,
) -> None:
    """Competencia fora do padrao AAAA-MM -> 422 (validacao do Pydantic)."""
    resposta = await client.post(
        f"/api/v1/sped/arquivos/{ARQUIVO_ID}/processar",
        json=_payload(competencia="2026-13"),
    )
    # Validacao do Pydantic (padrao FastAPI) gera 422 com envelope diferente
    assert resposta.status_code == 422


async def test_deve_devolver_422_quando_arquivo_tem_registro_desconhecido(
    client: AsyncClient,
    buscador_fake: BuscadorBytesArquivoFake,
) -> None:
    """Parser recusa tipo desconhecido -> 422 SPED_REGISTRO_DESCONHECIDO."""
    conteudo = "\r\n".join(
        [
            f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|",
            "|X999|campo1|campo2|",
        ]
    )
    buscador_fake.pre_cadastrar(CNPJ_TESTE, STORAGE_KEY, (conteudo + "\r\n").encode("ascii"))

    resposta = await client.post(f"/api/v1/sped/arquivos/{ARQUIVO_ID}/processar", json=_payload())
    assert resposta.status_code == 422
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "SPED_REGISTRO_DESCONHECIDO"


async def test_deve_devolver_422_quando_cnpj_do_arquivo_diverge_do_request(
    client: AsyncClient,
    buscador_fake: BuscadorBytesArquivoFake,
) -> None:
    """0000 do arquivo com CNPJ diferente do request -> 422 CNPJ_NAO_CONFERE."""
    conteudo = "\r\n".join(
        [
            f"|0000|{OUTRO_CNPJ}|ISENTO|20260301|20260331|1|SP|",  # CNPJ diferente
        ]
    )
    buscador_fake.pre_cadastrar(CNPJ_TESTE, STORAGE_KEY, (conteudo + "\r\n").encode("ascii"))

    resposta = await client.post(f"/api/v1/sped/arquivos/{ARQUIVO_ID}/processar", json=_payload())
    assert resposta.status_code == 422
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "CNPJ_NAO_CONFERE"


async def test_deve_devolver_200_vazio_quando_cnpj_nao_tem_dados(
    client: AsyncClient,
) -> None:
    """GET /{cnpj}/bens para CNPJ sem dados -> 200 com listas vazias."""
    resposta = await client.get(
        f"/api/v1/sped/{CNPJ_TESTE}/bens", params={"competencia": COMPETENCIA_TESTE}
    )
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["cnpj"] == CNPJ_TESTE
    assert corpo["competencia"] == COMPETENCIA_TESTE
    assert corpo["bens_cadastro"] == []
    assert corpo["movimentos"] == []
    assert corpo["saldos_ciap"] == []


async def test_deve_devolver_422_para_cnpj_invalido_na_consulta(
    client: AsyncClient,
) -> None:
    """GET /{cnpj}/bens com CNPJ de DV invalido -> 422 CNPJ_INVALIDO."""
    resposta = await client.get(
        "/api/v1/sped/12345678000100/bens", params={"competencia": COMPETENCIA_TESTE}
    )
    assert resposta.status_code == 422
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "CNPJ_INVALIDO"


async def test_deve_devolver_422_para_competencia_invalida_na_consulta(
    client: AsyncClient,
) -> None:
    """GET /{cnpj}/bens com competencia fora do padrao -> 422."""
    resposta = await client.get(
        f"/api/v1/sped/{CNPJ_TESTE}/bens", params={"competencia": "2026-13"}
    )
    assert resposta.status_code == 422


async def test_deve_reprocessar_sem_duplicar_registros(
    client: AsyncClient,
    buscador_fake: BuscadorBytesArquivoFake,
) -> None:
    """Reprocessar o mesmo arquivo duas vezes nao pode duplicar registros."""
    bytes_ = (CONTEUDO_SPED + "\r\n").encode("ascii")
    buscador_fake.pre_cadastrar(CNPJ_TESTE, STORAGE_KEY, bytes_)

    # 1a passada
    resposta1 = await client.post(f"/api/v1/sped/arquivos/{ARQUIVO_ID}/processar", json=_payload())
    assert resposta1.status_code == 200

    # 2a passada
    resposta2 = await client.post(f"/api/v1/sped/arquivos/{ARQUIVO_ID}/processar", json=_payload())
    assert resposta2.status_code == 200

    # Verifica que so ha um bem (o cadastro faz upsert por chave natural)
    consulta = await client.get(
        f"/api/v1/sped/{CNPJ_TESTE}/bens",
        params={"competencia": COMPETENCIA_TESTE},
    )
    corpo = consulta.json()
    assert len(corpo["bens_cadastro"]) == 1
