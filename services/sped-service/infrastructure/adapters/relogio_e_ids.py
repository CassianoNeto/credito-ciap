"""Implementacoes concretas dos ports `Relogio` e `GeradorId`.

O dominio nunca chama `datetime.now()` diretamente (regra do projeto:
dependencia externa via port, para teste deterministico). Estas classes
sao a unica fronteira com o relogio e o gerador de IDs do sistema.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4


class RelogioSistema:
    """Relogio do sistema, em UTC (timezone-aware)."""

    def agora(self) -> datetime:
        """Instante atual em UTC."""
        return datetime.now(tz=UTC)


class UuidGerador:
    """Gerador de identificadores unicos no formato canonico do UUID v4."""

    def novo(self) -> str:
        """Gera um identificador unico."""
        return str(uuid4())


__all__ = ["RelogioSistema", "UuidGerador"]
