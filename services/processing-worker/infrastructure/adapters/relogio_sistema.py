"""Relogio do sistema (UTC)."""

from __future__ import annotations

from datetime import UTC, datetime


class RelogioSistema:
    """Implementa a port `Relogio` com o relogio do sistema."""

    def agora(self) -> datetime:
        """Devolve o instante atual em UTC."""
        return datetime.now(UTC)
