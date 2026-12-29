"""Testes unitarios do value object CNPJ."""

from __future__ import annotations

import pytest

from domain.exceptions.empresa import CnpjInvalido
from domain.value_objects.cnpj import CNPJ
from tests.factories.cnpj_factory import cnpj_valido, formatar_cnpj


def test_deve_aceitar_cnpj_valido_e_normalizar_para_digitos() -> None:
    cnpj = CNPJ(cnpj_valido("123456780001"))

    assert cnpj.valor == "12345678000195"


def test_deve_aceitar_cnpj_formatado() -> None:
    cnpj = CNPJ(formatar_cnpj(cnpj_valido("123456780001")))

    assert cnpj.valor == "12345678000195"


def test_deve_formatar_cnpj_para_exibicao() -> None:
    cnpj = CNPJ(cnpj_valido("123456780001"))

    assert cnpj.formatado == "12.345.678/0001-95"


def test_deve_rejeitar_cnpj_com_digito_verificador_invalido() -> None:
    with pytest.raises(CnpjInvalido):
        CNPJ("12345678000100")


def test_deve_rejeitar_cnpj_com_quantidade_de_digitos_incorreta() -> None:
    with pytest.raises(CnpjInvalido):
        CNPJ("1234567800019")


def test_deve_rejeitar_cnpj_com_caracteres_nao_numericos() -> None:
    with pytest.raises(CnpjInvalido):
        CNPJ("abcdefghijklmn")
