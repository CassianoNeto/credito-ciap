"""Testes do validador de formato."""

from __future__ import annotations

import pytest
from contracts.ingestao.arquivo import TipoArquivo

from domain.exceptions.ingestao import FormatoArquivoInvalido
from domain.services.validador_formato import validar_formato


def test_deve_aceitar_sped_que_comeca_com_registro_0000() -> None:
    validar_formato(TipoArquivo.SPED_FISCAL, b"|0000|0100|EMPRESA|\r\n")


def test_deve_rejeitar_sped_sem_registro_0000() -> None:
    with pytest.raises(FormatoArquivoInvalido) as exc_info:
        validar_formato(TipoArquivo.SPED_FISCAL, b"|9999|abc")
    assert exc_info.value.codigo == "FORMATO_ARQUIVO_INVALIDO"
    assert exc_info.value.trecho_inicial == "|9999|"


def test_deve_aceitar_xml_com_raiz_nfeproc() -> None:
    validar_formato(
        TipoArquivo.XML_ENTRADA,
        b'<?xml version="1.0"?><nfeProc><NFe>x</NFe></nfeProc>',
    )


def test_deve_aceitar_xml_com_raiz_nfe() -> None:
    validar_formato(
        TipoArquivo.XML_ENTRADA,
        b"<NFe><infNFe>x</infNFe></NFe>",
    )


def test_deve_rejeitar_xml_com_raiz_desconhecida() -> None:
    with pytest.raises(FormatoArquivoInvalido) as exc_info:
        validar_formato(
            TipoArquivo.XML_ENTRADA,
            b'<?xml version="1.0"?><desconhecido/>',
        )
    assert exc_info.value.codigo == "FORMATO_ARQUIVO_INVALIDO"
    assert "nfeProc" in exc_info.value.motivo


def test_deve_rejeitar_xml_sem_raiz() -> None:
    with pytest.raises(FormatoArquivoInvalido):
        validar_formato(TipoArquivo.XML_ENTRADA, b"plain text")
