"""Testes do value object `Identidade` (RBAC e escopo de CNPJ)."""

from __future__ import annotations

import pytest

from domain.exceptions.autorizacao import PermissaoNegada
from domain.value_objects.identidade import ESCOPO_TOTAL, Identidade


def test_deve_conceder_todos_os_papeis_para_admin() -> None:
    identidade = Identidade(usuario_id="u1", papeis=frozenset({"ADMIN"}))

    assert identidade.tem_papel("ANALISTA") is True
    assert identidade.tem_papel("CONTADOR") is True


def test_deve_negar_papel_ausente_da_identidade() -> None:
    identidade = Identidade(usuario_id="u1", papeis=frozenset({"AUDITOR"}))

    assert identidade.tem_papel("CONTADOR") is False


def test_deve_negar_acesso_quando_nenhum_dos_papeis_exigidos_e_atendido() -> None:
    identidade = Identidade(usuario_id="u1", papeis=frozenset({"AUDITOR"}))

    with pytest.raises(PermissaoNegada):
        identidade.exige_papeis("ADMIN", "CONTADOR")


def test_deve_permitir_acesso_quando_um_dos_papeis_exigidos_e_atendido() -> None:
    identidade = Identidade(usuario_id="u1", papeis=frozenset({"CONTADOR"}))

    identidade.exige_papeis("ADMIN", "CONTADOR")


def test_deve_serializar_o_escopo_total_com_asterisco() -> None:
    identidade = Identidade(usuario_id="u1", papeis=frozenset({"ADMIN"}))

    cabecalhos = identidade.cabecalhos

    assert cabecalhos["X-User-Scope"] == ESCOPO_TOTAL
    assert cabecalhos["X-User-Id"] == "u1"


def test_deve_serializar_o_escopo_com_a_lista_de_cnpjs() -> None:
    identidade = Identidade(
        usuario_id="u1",
        papeis=frozenset({"CONTADOR"}),
        escopo_cnpjs=("12345678000195", "98765432000100"),
    )

    cabecalhos = identidade.cabecalhos

    assert cabecalhos["X-User-Scope"] == "12345678000195,98765432000100"
    assert cabecalhos["X-User-Roles"] == "CONTADOR"
