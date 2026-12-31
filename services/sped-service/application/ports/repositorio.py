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

    async def flush(self, cnpj: str, competencia: str, lote: LotePersistenciaSped) -> int:
        """Persiste o lote em uma unica transacao e devolve o numero de registros inseridos.

        `competencia` (formato `AAAA-MM`) e necessaria porque o arquivo SPED
        cobre uma competencia, mas os registros nao carregam esse campo: e
        o cabecalho 0000 que o declara.
        """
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

    Mantem um **cache LRU** de engines abertos (limite configuravel) para
    evitar reabrir o SQLite a cada operacao. Quando o limite e atingido,
    o engine menos recentemente usado e fechado.
    """

    def caminho_arquivo(self, cnpj: str) -> str:
        """Devolve o caminho do arquivo SQLite `sped-{cnpj}.sqlite`."""
        ...

    async def limpar_cache(self) -> None:
        """Fecha todas as conexoes em cache (usado em testes e shutdown)."""
        ...


class BuscadorBytesArquivo(Protocol):
    """Resolvedor dos bytes brutos de um arquivo armazenado por CNPJ + chave.

    O sped-service recebe apenas o `storage_key` publicado pelo
    `ingestion-service` no `JobIngestao`. Esta port baixa o conteudo do
    object storage (MinIO no MVP) para que o caso de uso possa fazer o
    parse linha-a-linha sem precisar conhecer o backend de armazenamento.

    `cnpj` entra na assinatura porque o bucket e resolvido por CNPJ
    (regra do Spec 01: bucket `ciap-{cnpj}`).
    """

    async def obter(self, cnpj: str, chave: str) -> bytes:
        """Devolve os bytes brutos do arquivo.

        Levanta `ErroDominio` (`ARQUIVO_NAO_ENCONTRADO`) quando o
        objeto nao existe no storage.
        """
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
