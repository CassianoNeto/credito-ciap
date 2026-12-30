"""Adapter HTTP de `ValidadorEmpresa` (chama o `companies-service`).

Faz `GET /api/v1/empresas/{cnpj}` no `companies-service` e devolve
`True` se a empresa existe (status 200) ou `False` caso contrario
(404 ou qualquer erro de rede).
"""

from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)


class HttpValidadorEmpresa:
    """Cliente HTTP do companies-service."""

    def __init__(
        self,
        *,
        base_url: str,
        timeout_segundos: float = 5.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_segundos
        self._client = client or httpx.AsyncClient(timeout=timeout_segundos)

    async def empresa_existe(self, cnpj: str) -> bool:
        """Devolve `True` se o companies-service responde 200 para o CNPJ."""
        url = f"{self._base_url}/api/v1/empresas/{cnpj}"
        try:
            resposta = await self._client.get(url)
        except httpx.HTTPError as exc:
            logger.warning(
                "falha de rede ao consultar companies-service",
                extra={"cnpj": cnpj, "url": url, "erro": str(exc)},
            )
            return False

        if resposta.status_code == 200:
            return True
        if resposta.status_code in (404, 422):
            return False

        logger.warning(
            "companies-service respondeu com status inesperado",
            extra={"cnpj": cnpj, "url": url, "status": resposta.status_code},
        )
        return False

    async def fechar(self) -> None:
        """Libera o cliente HTTP."""
        await self._client.aclose()
