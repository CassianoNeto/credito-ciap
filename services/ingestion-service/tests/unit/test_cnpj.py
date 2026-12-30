"""Testes do value object CNPJ."""

from __future__ import annotations

import pytest

from domain.exceptions.ingestao import ErroDominio
from domain.value_objects.cnpj import CNPJ, CnpjInvalido
from tests.factories.ingestao_factory import cnpj_valido


def test_deve_aceitar_cnpj_valido_e_normalizar_para_digitos() -> None:
    cnpj = CNPJ(cnpj_valido("123456780001"))
    assert cnpj.valor == "12345678000195"


def test_deve_aceitar_cnpj_formatado() -> None:
    cnpj = CNPJ("12.345.678/0001-95")
    assert cnpj.valor == "12345678000195"
    assert cnpj.formatado == "12.345.678/0001-95"


def test_deve_rejeitar_cnpj_com_dv_invalido() -> None:
    with pytest.raises(CnpjInvalido) as exc_info:
        CNPJ("12345678000100")
    assert exc_info.value.codigo == "CNPJ_INVALIDO"
    assert isinstance(exc_info.value, ErroDominio)


def test_deve_rejeitar_cnpj_com_poucos_digitos() -> None:
    with pytest.raises(CnpjInvalido):
        CNPJ("123456")


def test_deve_rejeitar_cnpj_com_caracteres_nao_numericos() -> None:
    with pytest.raises(CnpjInvalido):
        CNPJ("abcdefghijklmn")
