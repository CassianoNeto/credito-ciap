"""Value object de CNPJ com validacao de digito verificador (modulo 11).

Reutiliza o algoritmo do companies-service para manter o mesmo criterio de
validacao em todos os servicos. A implementacao foi copiada (e nao
compartilhada via import) para preservar o isolamento entre microsservicos:
cada servico tem o seu proprio `domain/` (regra 01-arquitetura-microservicos).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from domain.exceptions.ingestao import ErroDominio

_PESOS_PRIMEIRO_DV = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_PESOS_SEGUNDO_DV = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)


class CnpjInvalido(ErroDominio):
    """CNPJ com formato ou digito verificador invalido."""

    codigo = "CNPJ_INVALIDO"


def _calcular_dv(base: str, pesos: tuple[int, ...]) -> int:
    """Calcula o digito verificador pelo metodo modulo 11 da Receita Federal."""
    soma = sum(int(digito) * peso for digito, peso in zip(base, pesos, strict=True))
    resto = soma % 11
    return 0 if resto < 2 else 11 - resto


def _digitos_validos(digitos: str) -> bool:
    """Confere os dois digitos verificadores do CNPJ (modulo 11)."""
    if not digitos.isdigit():
        return False
    base = digitos[:12]
    if _calcular_dv(base, _PESOS_PRIMEIRO_DV) != int(digitos[12]):
        return False
    return _calcular_dv(base + digitos[12], _PESOS_SEGUNDO_DV) == int(digitos[13])


@dataclass(frozen=True)
class CNPJ:
    """CNPJ de 14 digitos, imutavel e validado na construcao.

    Aceita o valor formatado (00.000.000/0000-00) e normaliza para digitos.
    """

    valor: str

    def __post_init__(self) -> None:
        digitos = re.sub(r"\D", "", self.valor)
        if len(digitos) != 14:
            raise CnpjInvalido(f"CNPJ deve conter 14 digitos, recebido {len(digitos)}")
        if not _digitos_validos(digitos):
            raise CnpjInvalido(f"CNPJ {digitos} possui digito verificador invalido")
        object.__setattr__(self, "valor", digitos)

    @property
    def formatado(self) -> str:
        """CNPJ no formato 00.000.000/0000-00."""
        digitos = self.valor
        return f"{digitos[:2]}.{digitos[2:5]}.{digitos[5:8]}/{digitos[8:12]}-{digitos[12:]}"

    def __str__(self) -> str:
        return self.valor
