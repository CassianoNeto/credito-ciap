"""Ports de saida do credit-service.

Interfaces de dependencias externas, consumidas pelos casos de uso.
Implementacoes vivem em `infrastructure/` e **nao herdam** destes
Protocols (ADR-001): a conformidade e garantida pela tipagem estrutural
do mypy.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol

from contracts.common.tipos import RegimeTributario

from domain.entities.movimentacao_bem import MovimentacaoBem
from domain.entities.saldo_ciap import SaldoCiap
from domain.value_objects.competencia import Competencia
from domain.value_objects.limite_apropriacao import LimiteApropriacao


@dataclass(frozen=True, slots=True)
class BemSped:
    """Bem cadastrado no Bloco 0300, como exposto pelo sped-service."""

    cod_ind_bem: str
    valor_total: Decimal


@dataclass(frozen=True, slots=True)
class SaldoSpedG110:
    """Coeficientes de creditamento declarados no Bloco G110 da competencia."""

    competencia: Competencia
    vl_bc_tot: Decimal
    vl_icms: Decimal


class FonteMovimentacoesSped(Protocol):
    """Origem dos registros do Bloco G necessarios a apuracao.

    Implementado por um adapter HTTP que conversa com o sped-service - o
    credit-service nunca acessa o banco de outro servico.
    """

    async def obter_movimentacoes(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[MovimentacaoBem, ...]:
        """Movimentacoes G125 do intervalo informado (inclusivo)."""
        ...

    async def obter_bens(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[BemSped, ...]:
        """Bens cadastrados no Bloco 0300 do intervalo informado."""
        ...

    async def obter_saldos(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[SaldoSpedG110, ...]:
        """Coeficientes de creditamento G110 do intervalo informado."""
        ...


class RepositorioParametrosTributarios(Protocol):
    """Parametros tributarios versionados (vigencia + fundamento legal)."""

    async def obter_limite_apropriacao(
        self, *, uf: str, regime: RegimeTributario, data: date
    ) -> LimiteApropriacao | None:
        """Limite vigente na data, ou `None` quando nao existe parametro.

        O `None` **nao** significa limite zero: o caso de uso traduz a
        ausencia em `ParametroTributarioNaoEncontrado` (regra 02).
        """
        ...


class RepositorioApuracaoCiap(Protocol):
    """Persistencia das apuracoes de credito do proprio servico."""

    async def salvar_saldo(self, saldo: SaldoCiap) -> None:
        """Grava (upsert) o saldo da competencia."""
        ...

    async def salvar_parcelas(self, cnpj: str, parcelas: tuple[ParcelaApurada, ...]) -> None:
        """Grava (upsert) as parcelas apropriadas na competencia."""
        ...

    async def obter_saldo(self, *, cnpj: str, competencia: Competencia) -> SaldoCiap | None:
        """Saldo apurado na competencia, ou `None` se nunca apurado."""
        ...

    async def listar_parcelas(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[ParcelaApurada, ...]:
        """Parcelas apropriadas no intervalo informado."""
        ...


@dataclass(frozen=True, slots=True)
class ParcelaApurada:
    """Parcela de credito apropriada em uma competencia.

    `codigo` identifica o bem (COD_IND_BEM) que originou a parcela.
    """

    numero: int
    valor: Decimal
    competencia: Competencia
    codigo: str


__all__ = [
    "BemSped",
    "FonteMovimentacoesSped",
    "ParcelaApurada",
    "RepositorioApuracaoCiap",
    "RepositorioParametrosTributarios",
    "SaldoSpedG110",
]
