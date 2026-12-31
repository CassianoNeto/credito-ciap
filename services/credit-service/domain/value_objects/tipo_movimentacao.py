"""Codigos de movimentacao do bem no Bloco G (registro G125).

Copia de dominio do credit-service (regra de isolamento: cada servico tem
a sua propria copia). A semantica de cada codigo e a mesma do contrato
`contracts.sped.registros.MovimentoCIAP`; a conversao entre os dois
acontece na camada de interfaces, onde um codigo desconhecido e recusado
explicitamente - nunca ignorado em silencio.
"""

from __future__ import annotations

from enum import StrEnum

_ENTRADAS = frozenset({"IM", "CI", "MC"})
_GERAM_CREDITO = frozenset({"IM", "CI", "MC"})
_SAIDAS = frozenset({"BA", "AT", "PE", "OT"})
_ESTORNO_TOTAL = frozenset({"PE"})


class TipoMovimentacaoCiap(StrEnum):
    """Movimentacao de bem ou componente do ativo imobilizado."""

    SI = "SI"
    """Saldo inicial de bens imobilizados (abertura)."""

    IM = "IM"
    """Imobilizacao de bem individual: ENTRADA, gera as 48 parcelas."""

    IA = "IA"
    """Imobilizacao em andamento (componente): nao gera credito ate a conclusao (CI)."""

    CI = "CI"
    """Conclusao de imobilizacao em andamento: ENTRADA, marca o inicio das 48 parcelas."""

    MC = "MC"
    """Imobilizacao oriunda do ativo circulante: ENTRADA, gera as 48 parcelas."""

    BA = "BA"
    """Baixa do bem: SAIDA, estorno proporcional do saldo remanescente."""

    AT = "AT"
    """Alienacao ou transferencia: SAIDA, estorno proporcional."""

    PE = "PE"
    """Perecimento, extravio ou deterioracao: SAIDA, estorno TOTAL do saldo remanescente."""

    OT = "OT"
    """Outras saidas do imobilizado: SAIDA, estorno proporcional."""

    @property
    def eh_entrada(self) -> bool:
        """A movimentacao traz bem novo para o imobilizado."""
        return self.value in _ENTRADAS

    @property
    def gera_credito(self) -> bool:
        """A movimentacao origina as 48 parcelas de apropriacao.

        `IA` (imobilizacao em andamento) nao gera credito: o credito nasce
        com a conclusao (`CI`), que e quando o bem passa a existir.
        """
        return self.value in _GERAM_CREDITO

    @property
    def eh_saida(self) -> bool:
        """A movimentacao retira o bem do imobilizado."""
        return self.value in _SAIDAS

    @property
    def estorno_total(self) -> bool:
        """A saida estorna todo o saldo remanescente, sem proporcionalidade."""
        return self.value in _ESTORNO_TOTAL
