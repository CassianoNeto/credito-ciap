"""Adaptadores das dependencias externas do companies-service."""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import uuid4

from application.ports.repositories import GeradorId, Relogio


class RelogioSistema(Relogio):
    """Relogio do sistema (UTC). Implementacao de producao do port `Relogio`."""

    def agora(self) -> date:
        """Data corrente em UTC."""
        return datetime.now(UTC).date()


class UuidGerador(GeradorId):
    """Gerador de identificadores UUID v4. Implementacao de producao do port `GeradorId`."""

    def novo(self) -> str:
        """Gera um UUID v4 em formato canonico."""
        return str(uuid4())
