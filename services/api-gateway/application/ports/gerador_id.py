"""Port de geracao de identificadores (trace id)."""

from __future__ import annotations

from typing import Protocol


class GeradorId(Protocol):
    """Gera identificadores unicos para correlacionar requisicao e logs."""

    def novo(self) -> str:
        """Devolve um identificador unico."""
        ...
