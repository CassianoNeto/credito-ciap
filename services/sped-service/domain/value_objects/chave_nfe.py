"""Value object de ChaveNFe com validacao de DV modulo 11.

A logica segue o Anexo I do Manual de Orientacao do Contribuinte (NF-e):
* 43 primeiros digitos: codigo aleatorio + DV
* 44o digito: DV calculado por modulo 11 sobre os 43 anteriores.

Como o sped-service recebe `chave_nfe` ja como string de 44 digitos,
o VO **confere** o DV. Em caso de DV invalido, levanta `ChaveNfeInvalida`
(**nao-abortivo**, registrado como erro no response pelo caso de uso).
"""

from __future__ import annotations

from dataclasses import dataclass

from domain.exceptions.sped import ChaveNfeInvalida, ErroDominio

_PESOS_DV = (2, 3, 4, 5, 6, 7, 8, 9)


class CNPJInvalido(ErroDominio):
    """CNPJ com formato ou DV invalido (reuso do sped-service)."""

    codigo = "CNPJ_INVALIDO"


def _calcular_dv(base43: str) -> int:
    """Calcula o DV (modulo 11) sobre os 43 primeiros digitos."""
    soma = 0
    for indice, digito in enumerate(reversed(base43)):
        soma += int(digito) * _PESOS_DV[indice % 8]
    resto = soma % 11
    return 0 if resto < 2 else 11 - resto


def _digito_verificador_valido(chave44: str) -> bool:
    """Confere se o 44o digito da chave e o DV modulo 11 correto."""
    if len(chave44) != 44 or not chave44.isdigit():
        return False
    return _calcular_dv(chave44[:43]) == int(chave44[43])


@dataclass(frozen=True)
class ChaveNFe:
    """Chave de acesso da NF-e com 44 digitos e DV modulo 11 validado."""

    valor: str

    def __post_init__(self) -> None:
        if len(self.valor) != 44 or not self.valor.isdigit():
            raise ChaveNfeInvalida(self.valor)
        if not _digito_verificador_valido(self.valor):
            raise ChaveNfeInvalida(self.valor)

    @property
    def cnpj_emissor(self) -> str:
        """CNPJ do emissor da NF-e (posicao 6-19 da chave)."""
        return self.valor[6:20]

    def __str__(self) -> str:
        return self.valor


def tentar_chave_nfe(valor: str) -> ChaveNFe | None:
    """Tenta construir uma ChaveNFe valida; devolve `None` em caso de DV invalido.

    Util para o parser: erros de DV na chave sao **nao-abortivos** (regra
    do sped-service - registro do erro, parse continua).
    """
    try:
        return ChaveNFe(valor)
    except ChaveNfeInvalida:
        return None


@dataclass(frozen=True)
class CNPJ:
    """CNPJ de 14 digitos com DV modulo 11 validado.

    Reaproveita a logica do companies-service e do ingestion-service (regra
    de isolamento: cada servico tem a sua propria copia).
    """

    valor: str

    def __post_init__(self) -> None:
        digitos = "".join(c for c in self.valor if c.isdigit())
        if len(digitos) != 14:
            raise CNPJInvalido(f"CNPJ deve conter 14 digitos, recebido {len(digitos)}")
        pesos1 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
        pesos2 = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
        soma1 = sum(int(d) * p for d, p in zip(digitos[:12], pesos1, strict=True))
        dv1 = 0 if soma1 % 11 < 2 else 11 - (soma1 % 11)
        if dv1 != int(digitos[12]):
            raise CNPJInvalido(f"CNPJ {digitos} possui DV invalido")
        soma2 = sum(int(d) * p for d, p in zip(digitos[:13], pesos2, strict=True))
        dv2 = 0 if soma2 % 11 < 2 else 11 - (soma2 % 11)
        if dv2 != int(digitos[13]):
            raise CNPJInvalido(f"CNPJ {digitos} possui DV invalido")
        object.__setattr__(self, "valor", digitos)

    def __str__(self) -> str:
        return self.valor
