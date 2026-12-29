"""Tipos base compartilhados: money, competencia, paginacao e enums transversais."""

from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

CEM_CENTAVOS = Decimal("0.01")
TOLERANCIA_CONCILIACAO = Decimal("0.01")

_ANO_MINIMO = 2000
_ANO_MAXIMO = 2100


class RegimeTributario(StrEnum):
    """Regime de tributacao da empresa, para fins de apropriacao do credito de ICMS."""

    REAL = "REAL"
    PRESUMIDO = "PRESUMIDO"

    @property
    def limita_apropriacao(self) -> bool:
        """Presumido tem apropriacao do credito sobre imobilizado limitada."""
        return self is RegimeTributario.PRESUMIDO


class Uf(StrEnum):
    """Unidades da federacao."""

    AC = "AC"
    AL = "AL"
    AP = "AP"
    AM = "AM"
    BA = "BA"
    CE = "CE"
    DF = "DF"
    ES = "ES"
    GO = "GO"
    MA = "MA"
    MT = "MT"
    MS = "MS"
    MG = "MG"
    PA = "PA"
    PB = "PB"
    PR = "PR"
    PE = "PE"
    PI = "PI"
    RJ = "RJ"
    RN = "RN"
    RS = "RS"
    RO = "RO"
    RR = "RR"
    SC = "SC"
    SP = "SP"
    SE = "SE"
    TO = "TO"


class Money(BaseModel):
    """Valor monetario em reais. Decimal com 2 casas, sem float em nenhum ponto do caminho."""

    model_config = ConfigDict(frozen=True)

    valor: Decimal = Field(description="Valor em BRL com 2 casas decimais")

    @field_validator("valor")
    @classmethod
    def _quantizar(cls, valor: Decimal) -> Decimal:
        if valor != valor.quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP):
            raise ValueError("valor monetario deve ter no maximo 2 casas decimais")
        return valor.quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP)

    def __add__(self, other: Money) -> Money:
        return Money(valor=self.valor + other.valor)

    def __sub__(self, other: Money) -> Money:
        return Money(valor=self.valor - other.valor)

    def __mul__(self, fator: Decimal) -> Money:
        return Money(valor=(self.valor * fator).quantize(CEM_CENTAVOS, rounding=ROUND_HALF_UP))


class Percentual(BaseModel):
    """Percentual/indice no intervalo 0..1, com 6 casas decimais."""

    model_config = ConfigDict(frozen=True)

    valor: Decimal = Field(ge=Decimal("0"), le=Decimal("1"))

    @field_validator("valor")
    @classmethod
    def _validar_casas(cls, valor: Decimal) -> Decimal:
        return valor.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


class Competencia(BaseModel):
    """Competencia mensal (ano-mes). Sempre representada pelo primeiro dia do mes."""

    model_config = ConfigDict(frozen=True)

    ano: int = Field(ge=_ANO_MINIMO, le=_ANO_MAXIMO)
    mes: int = Field(ge=1, le=12)

    @property
    def valor(self) -> str:
        """Representacao canonica 'AAAA-MM' (ordenavel lexicograficamente)."""
        return f"{self.ano:04d}-{self.mes:02d}"

    @property
    def primeiro_dia(self) -> date:
        return date(self.ano, self.mes, 1)

    def __str__(self) -> str:
        return self.valor

    def _ordem(self) -> tuple[int, int]:
        return (self.ano, self.mes)

    def __lt__(self, other: Competencia) -> bool:
        return self._ordem() < other._ordem()

    def __le__(self, other: Competencia) -> bool:
        return self._ordem() <= other._ordem()

    def __gt__(self, other: Competencia) -> bool:
        return self._ordem() > other._ordem()

    def __ge__(self, other: Competencia) -> bool:
        return self._ordem() >= other._ordem()


class PeriodoCompetencia(BaseModel):
    """Intervalo de competencias para consultas."""

    model_config = ConfigDict(frozen=True)

    de: Competencia | None = None
    ate: Competencia | None = None

    def contem(self, competencia: Competencia) -> bool:
        if self.de is not None and competencia < self.de:
            return False
        return not (self.ate is not None and competencia > self.ate)


class Cnpj(BaseModel):
    """CNPJ de 14 digitos. A validacao de DV e feita no dominio; aqui so o formato."""

    model_config = ConfigDict(frozen=True)

    valor: str = Field(min_length=14, max_length=18)

    @field_validator("valor")
    @classmethod
    def _normalizar(cls, valor: str) -> str:
        digitos = re.sub(r"\D", "", valor)
        if len(digitos) != 14:
            raise ValueError("CNPJ deve conter 14 digitos")
        return digitos

    def __str__(self) -> str:
        return self.valor


class ChaveNfe(BaseModel):
    """Chave de acesso da NF-e com 44 digitos. DV validado no dominio."""

    model_config = ConfigDict(frozen=True)

    valor: str = Field(min_length=44, max_length=44)

    @field_validator("valor")
    @classmethod
    def _somente_digitos(cls, valor: str) -> str:
        if not re.fullmatch(r"\d{44}", valor):
            raise ValueError("chave de NF-e deve conter exatamente 44 digitos")
        return valor

    def __str__(self) -> str:
        return self.valor


def _normalizar_cnpj(valor: str) -> str:
    """Normaliza um CNPJ para os 14 digitos, preservando o formato no JSON."""
    digitos = re.sub(r"\D", "", valor)
    if len(digitos) != 14:
        raise ValueError("CNPJ deve conter 14 digitos")
    return digitos


def _somente_digitos_chave(valor: str) -> str:
    """Valida o formato da chave de NF-e (44 digitos)."""
    if not re.fullmatch(r"\d{44}", valor):
        raise ValueError("chave de NF-e deve conter exatamente 44 digitos")
    return valor


CnpjTexto = Annotated[str, AfterValidator(_normalizar_cnpj)]
"""CNPJ serializado como texto simples no JSON (`"cnpj": "12345678000195"`)."""

ChaveNfeTexto = Annotated[str, AfterValidator(_somente_digitos_chave)]
"""Chave de NF-e serializada como texto simples no JSON."""
