"""Adapters de Relogio e GeradorId (implementacoes de producao)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4


class RelogioSistema:
    """Relogio do sistema (UTC). Implementacao de producao do port `Relogio`."""

    def agora(self) -> datetime:
        """Instante atual em UTC (timezone-aware)."""
        return datetime.now(UTC)


class UuidGerador:
    """Gerador de identificadores UUID v4. Implementacao de producao do port `GeradorId`."""

    def novo(self) -> str:
        """Gera um UUID v4 em formato canonico."""
        return str(uuid4())
