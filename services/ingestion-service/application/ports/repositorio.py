"""Ports de saida do ingestion-service: persistencia e geradores.

Implementacoes concretas ficam em `infrastructure/persistence/repositories/`
e `infrastructure/adapters/`. Nenhuma classe aqui importa SQLAlchemy,
FastAPI ou qualquer framework.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from domain.entities.arquivo import Arquivo
from domain.entities.lote_xml import LoteXml


class RepositorioArquivo(Protocol):
    """Persistencia dos arquivos ingeridos."""

    async def obter_por_id(self, arquivo_id: str) -> Arquivo | None:
        """Busca o arquivo pelo identificador. Devolve `None` se nao existir."""
        ...

    async def obter_por_idempotencia(
        self,
        *,
        cnpj: str,
        competencia: str,
        tipo: str,
        sha256: str,
    ) -> Arquivo | None:
        """Busca o arquivo pela chave natural (idempotencia)."""
        ...

    async def salvar(self, arquivo: Arquivo) -> None:
        """Insere ou atualiza o arquivo conforme a chave natural."""
        ...

    async def listar_por_lote(self, lote_id: str) -> tuple[Arquivo, ...]:
        """Lista os arquivos que compoem um lote XML, na ordem do manifesto."""
        ...


class RepositorioLoteXml(Protocol):
    """Persistencia dos lotes de XML."""

    async def obter_por_id(self, lote_id: str) -> LoteXml | None:
        """Busca o lote pelo identificador. Devolve `None` se nao existir."""
        ...

    async def obter_por_idempotencia(
        self,
        *,
        cnpj: str,
        competencia: str,
        idempotency_key: str,
    ) -> LoteXml | None:
        """Busca o lote pela chave natural (idempotencia)."""
        ...

    async def salvar(self, lote: LoteXml) -> None:
        """Persiste o lote com seus arquivos (transacao unica)."""
        ...


class Relogio(Protocol):
    """Fonte de data/hora. Injetada para manter os testes deterministicos."""

    def agora(self) -> datetime:
        """Instante atual (UTC)."""
        ...


class GeradorId(Protocol):
    """Gerador de identificadores unicos (UUID v4 em formato canonico)."""

    def novo(self) -> str:
        """Gera um identificador unico."""
        ...
