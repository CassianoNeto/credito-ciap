"""Port de publicacao do progresso (Redis Pub/Sub).

O worker **nao** fala com o browser: publica o evento e o `analytics-service`
repassa ao dashboard via SSE.
"""

from __future__ import annotations

from typing import Protocol

from domain.entities.status_empresa import StatusEmpresa


class PublicadorProgresso(Protocol):
    """Publica o progresso do processamento."""

    async def publicar(self, status: StatusEmpresa, *, trace_id: str) -> None:
        """Publica o evento de progresso da empresa."""
        ...
