"""Fakes em memoria para os testes unitarios do credit-service.

As implementacoes **nao herdam** dos Protocols: a conformidade e
estrutural (ADR-001 - herdar de `typing.Protocol` quebra o `__init__`).
"""

from __future__ import annotations

from datetime import date

from contracts.common.tipos import RegimeTributario

from application.ports.credito import (
    BemSped,
    ParcelaApurada,
    SaldoSpedG110,
)
from domain.entities.movimentacao_bem import MovimentacaoBem
from domain.entities.saldo_ciap import SaldoCiap
from domain.value_objects.competencia import Competencia
from domain.value_objects.limite_apropriacao import LimiteApropriacao


class FonteMovimentacoesSpedFake:
    """Fonte do Bloco G em memoria."""

    def __init__(self) -> None:
        self.movimentos: list[MovimentacaoBem] = []
        self.bens: list[BemSped] = []
        self.saldos: list[SaldoSpedG110] = []

    def cadastrar_movimento(self, movimento: MovimentacaoBem) -> None:
        self.movimentos.append(movimento)

    def cadastrar_bem(self, bem: BemSped) -> None:
        self.bens.append(bem)

    def cadastrar_saldo(self, saldo: SaldoSpedG110) -> None:
        self.saldos.append(saldo)

    async def obter_movimentacoes(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[MovimentacaoBem, ...]:
        return tuple(m for m in self.movimentos if de <= m.competencia <= ate)

    async def obter_bens(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[BemSped, ...]:
        return tuple(self.bens)

    async def obter_saldos(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[SaldoSpedG110, ...]:
        return tuple(s for s in self.saldos if de <= s.competencia <= ate)


class RepositorioParametrosTributariosFake:
    """Parametros tributarios em memoria.

    `limite` e None por padrao: e assim que se testa a ausencia do
    parametro (erro explicito, nunca zero silencioso).
    """

    def __init__(self, limite: LimiteApropriacao | None = None) -> None:
        self.limite = limite
        self.consultas: list[tuple[str, RegimeTributario, date]] = []

    async def obter_limite_apropriacao(
        self, *, uf: str, regime: RegimeTributario, data: date
    ) -> LimiteApropriacao | None:
        self.consultas.append((uf, regime, data))
        if self.limite is None:
            return None
        if not self.limite.vigente_em(data):
            return None
        return self.limite


class RepositorioApuracaoCiapFake:
    """Apuracoes em memoria, com chave (cnpj, competencia)."""

    def __init__(self) -> None:
        self.saldos: dict[tuple[str, str], SaldoCiap] = {}
        self.parcelas: dict[tuple[str, str], list[ParcelaApurada]] = {}

    async def salvar_saldo(self, saldo: SaldoCiap) -> None:
        self.saldos[(saldo.cnpj, str(saldo.competencia))] = saldo

    async def salvar_parcelas(self, cnpj: str, parcelas: tuple[ParcelaApurada, ...]) -> None:
        self.parcelas[(cnpj, str(parcelas[0].competencia))] = list(parcelas) if parcelas else []

    async def obter_saldo(self, *, cnpj: str, competencia: Competencia) -> SaldoCiap | None:
        return self.saldos.get((cnpj, str(competencia)))

    async def listar_parcelas(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[ParcelaApurada, ...]:
        parcelas: list[ParcelaApurada] = []
        for (chave_cnpj, _), lista in self.parcelas.items():
            if chave_cnpj != cnpj:
                continue
            parcelas.extend(p for p in lista if de <= p.competencia <= ate)
        return tuple(parcelas)


__all__ = [
    "FonteMovimentacoesSpedFake",
    "RepositorioApuracaoCiapFake",
    "RepositorioParametrosTributariosFake",
]
