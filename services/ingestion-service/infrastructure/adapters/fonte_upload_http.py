"""Fonte de bytes: upload HTTP multipart (FastAPI `UploadFile`).

Adapta um `UploadFile` do Starlette/FastAPI para o port `FonteArquivo`.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol


class _UploadFileLike(Protocol):
    """Subset de `fastapi.UploadFile` usado pela fonte."""

    @property
    def size(self) -> int | None: ...

    async def read(self, size: int = -1) -> bytes: ...


class FonteUploadHttp:
    """Fonte HTTP: encapsula um `UploadFile` do FastAPI.

    `tamanho_total` devolve `UploadFile.size` quando conhecido, ou `None`
    quando o cliente enviou o upload sem Content-Length confiavel.
    """

    def __init__(self, arquivo: _UploadFileLike) -> None:
        self._arquivo = arquivo

    async def chunks(self, tamanho_chunk: int) -> AsyncIterator[bytes]:
        """Itera sobre o conteudo do `UploadFile` em blocos de ate `tamanho_chunk`."""
        while True:
            pedaco = await self._arquivo.read(tamanho_chunk)
            if not pedaco:
                return
            yield pedaco

    async def tamanho_total(self) -> int | None:
        """Tamanho total conhecido do upload (`Content-Length` no Starlette)."""
        return self._arquivo.size
