"""Ports de saida do sped-service.

Interfaces das dependencias externas. Implementadas em
`infrastructure/persistence/repositories/` e `infrastructure/adapters/`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from application.dto.sped_dto import (
    BemCadastroResumo,
    BemMovimentoResumo,
    CiapSaldoResumo,
    LotePersistenciaSped,
)


class RepositorioRegistrosSped(Protocol):
    """Persistencia dos registros do SPED (Bloco 0, Bloco C, Bloco G).

    Um arquivo SQLite **por CNPJ** (caminho deterministico via
    `ArmazenamentoSped`). O repositorio **e criado sob demanda** pelo
    container (cache LRU de conexoes - ver Fase 3).
    """

    async def flush(self, cnpj: str, lote: LotePersistenciaSped) -> int:
        """Persiste o lote em uma unica transacao e devolve o numero de registros inseridos."""
        ...

    async def limpar_competencia(self, cnpj: str, competencia: str) -> int:
        """Remove todos os registros de uma competencia (para reprocessamento).

        Afeta: ciap_saldos, bem_movimentos (da competencia), notas_entrada
        (da competencia). Devolve o numero de registros removidos.
        """
        ...

    async def listar_bens(self, cnpj: str, competencia: str) -> tuple[BemCadastroResumo, ...]:
        """Lista os bens cadastrados (Bloco 0300) - sem filtro por competencia.

        O bem tem existencia independente do periodo; a vinculacao com a
        competencia vem pelas movimentacoes.
        """
        ...

    async def listar_movimentos(
        self, cnpj: str, competencia: str
    ) -> tuple[BemMovimentoResumo, ...]:
        """Lista as movimentacoes (Bloco G125) da competencia."""
        ...

    async def listar_saldos_ciap(self, cnpj: str, competencia: str) -> tuple[CiapSaldoResumo, ...]:
        """Lista os saldos CIAP (Bloco G110) da competencia."""
        ...


class ArmazenamentoSped(Protocol):
    """Resolvedor do caminho do arquivo SQLite por CNPJ.

    Mantem um **cache LRU** de conexoes abertas (limite configuravel) para
    evitar reabrir o SQLite a cada operacao. Quando o limite e atingido,
    a conexao menos recentemente usada e fechada.
    """

    def caminho_arquivo(self, cnpj: str) -> str:
        """Devolve o caminho do arquivo SQLite `sped-{cnpj}.sqlite`."""
        ...

    def limpar_cache(self) -> None:
        """Fecha todas as conexoes em cache (usado em testes e shutdown)."""
        ...


class Relogio(Protocol):
    """Fonte de data/hora. Injetada para manter os testes deterministicos."""

    def agora(self) -> datetime:
        """Instante atual (UTC, timezone-aware)."""
        ...


class GeradorId(Protocol):
    """Gerador de identificadores unicos (UUID v4 em formato canonico)."""

    def novo(self) -> str:
        """Gera um identificador unico."""
        ...
