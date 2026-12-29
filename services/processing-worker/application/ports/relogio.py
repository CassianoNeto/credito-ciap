"""Port de relogio (tempo do dominio)."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol


class Relogio(Protocol):
    """Fornece o instante atual, de forma deterministica em teste."""

    def agora(self) -> datetime:
        """Devolve o instante atual (UTC)."""
        ...
