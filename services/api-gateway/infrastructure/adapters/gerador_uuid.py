"""Gerador de identificadores baseado em UUID4."""

from __future__ import annotations

from uuid import uuid4


class GeradorUuid:
    """Gera identificadores unicos e opacos (trace id)."""

    def novo(self) -> str:
        """Devolve um identificador unico em hexadecimal."""
        return uuid4().hex
