"""Geradores de dados de teste.

Fornece CNPJs **validos** (com digito verificador correto), calculados e nao
chumbados no codigo - assim os testes nao dependem de um numero magico.
"""

from __future__ import annotations

_PESOS_PRIMEIRO_DV = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_PESOS_SEGUNDO_DV = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)


def _calcular_dv(base: str, pesos: tuple[int, ...]) -> int:
    soma = sum(int(digito) * peso for digito, peso in zip(base, pesos, strict=True))
    resto = soma % 11
    return 0 if resto < 2 else 11 - resto


def cnpj_valido(base12: str) -> str:
    """Completa os dois digitos verificadores de uma base de 12 digitos."""
    if len(base12) != 12 or not base12.isdigit():
        raise ValueError("a base do CNPJ deve ter 12 digitos numericos")
    primeiro = _calcular_dv(base12, _PESOS_PRIMEIRO_DV)
    segundo = _calcular_dv(base12 + str(primeiro), _PESOS_SEGUNDO_DV)
    return base12 + str(primeiro) + str(segundo)


def cnpj_de_indice(indice: int) -> str:
    """Gera um CNPJ valido e deterministico a partir de um indice."""
    return cnpj_valido(f"1234567800{indice:02d}")


def formatar_cnpj(cnpj: str) -> str:
    """Formata o CNPJ no padrao 00.000.000/0000-00."""
    return f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}"
