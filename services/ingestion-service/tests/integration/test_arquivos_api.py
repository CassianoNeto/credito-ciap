"""Testes de integracao da API HTTP do ingestion-service."""

from __future__ import annotations

import io

import pytest
from contracts.common.erros import ErroResponse
from httpx import AsyncClient

from tests.factories.ingestao_factory import sped_valido

pytestmark = pytest.mark.integration


async def test_deve_registrar_upload_de_sped_e_devolver_202(client: AsyncClient) -> None:
    resposta = await client.post(
        "/api/v1/ingestao/arquivos",
        data={
            "cnpj": "12.345.678/0001-95",
            "tipo": "SPED_FISCAL",
            "competencia": "2026-12",
            "nome_original": "sped-dez.txt",
        },
        files={"arquivo": ("sped-dez.txt", io.BytesIO(sped_valido()), "text/plain")},
    )
    assert resposta.status_code == 202
    corpo = resposta.json()
    assert corpo["arquivo"]["status"] == "VALIDADO"
    assert corpo["arquivo"]["cnpj"] == "12345678000195"
    assert len(corpo["arquivo"]["sha256"]) == 64


async def test_deve_devolver_arquivo_id_original_em_upload_repetido(client: AsyncClient) -> None:
    payload = {
        "cnpj": "12.345.678/0001-95",
        "tipo": "SPED_FISCAL",
        "competencia": "2026-12",
        "nome_original": "sped.txt",
    }
    files = {"arquivo": ("sped.txt", io.BytesIO(sped_valido()), "text/plain")}
    r1 = await client.post("/api/v1/ingestao/arquivos", data=payload, files=files)
    r2 = await client.post("/api/v1/ingestao/arquivos", data=payload, files=files)
    assert r1.status_code == 202
    assert r2.status_code == 202
    assert r1.json()["arquivo"]["id"] == r2.json()["arquivo"]["id"]
    assert "idempotente" in r2.json()["mensagem"].lower()


async def test_deve_rejeitar_sped_sem_registro_0000_com_422(client: AsyncClient) -> None:
    resposta = await client.post(
        "/api/v1/ingestao/arquivos",
        data={
            "cnpj": "12.345.678/0001-95",
            "tipo": "SPED_FISCAL",
            "competencia": "2026-12",
            "nome_original": "errado.txt",
        },
        files={"arquivo": ("errado.txt", io.BytesIO(b"|9999|errado"), "text/plain")},
    )
    assert resposta.status_code == 422
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "FORMATO_ARQUIVO_INVALIDO"


async def test_deve_rejeitar_xml_com_raiz_desconhecida_com_422(client: AsyncClient) -> None:
    resposta = await client.post(
        "/api/v1/ingestao/arquivos",
        data={
            "cnpj": "12.345.678/0001-95",
            "tipo": "XML_ENTRADA",
            "competencia": "2026-12",
            "nome_original": "x.xml",
        },
        files={"arquivo": ("x.xml", io.BytesIO(b"<desconhecido/>"), "application/xml")},
    )
    assert resposta.status_code == 422
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "FORMATO_ARQUIVO_INVALIDO"


async def test_deve_rejeitar_cnpj_invalido_com_422(client: AsyncClient) -> None:
    resposta = await client.post(
        "/api/v1/ingestao/arquivos",
        data={
            "cnpj": "12345678000100",
            "tipo": "SPED_FISCAL",
            "competencia": "2026-12",
            "nome_original": "x.txt",
        },
        files={"arquivo": ("x.txt", io.BytesIO(sped_valido()), "text/plain")},
    )
    assert resposta.status_code == 422
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "CNPJ_INVALIDO"


async def test_deve_rejeitar_competencia_invalida_com_422(client: AsyncClient) -> None:
    resposta = await client.post(
        "/api/v1/ingestao/arquivos",
        data={
            "cnpj": "12.345.678/0001-95",
            "tipo": "SPED_FISCAL",
            "competencia": "2026-13",
            "nome_original": "x.txt",
        },
        files={"arquivo": ("x.txt", io.BytesIO(sped_valido()), "text/plain")},
    )
    assert resposta.status_code == 422


async def test_deve_consultar_arquivo_por_id(client: AsyncClient) -> None:
    upload = await client.post(
        "/api/v1/ingestao/arquivos",
        data={
            "cnpj": "12.345.678/0001-95",
            "tipo": "SPED_FISCAL",
            "competencia": "2026-12",
            "nome_original": "x.txt",
        },
        files={"arquivo": ("x.txt", io.BytesIO(sped_valido()), "text/plain")},
    )
    arquivo_id = upload.json()["arquivo"]["id"]
    resposta = await client.get(f"/api/v1/ingestao/arquivos/{arquivo_id}")
    assert resposta.status_code == 200
    assert resposta.json()["id"] == arquivo_id


async def test_deve_devolver_404_para_arquivo_inexistente(client: AsyncClient) -> None:
    resposta = await client.get("/api/v1/ingestao/arquivos/inexistente")
    assert resposta.status_code == 404
    corpo = ErroResponse(**resposta.json())
    assert corpo.codigo == "ARQUIVO_NAO_ENCONTRADO"


async def test_health_live_deve_retornar_200(client: AsyncClient) -> None:
    resposta = await client.get("/health/live")
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "ok"
