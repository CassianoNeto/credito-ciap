"""Fonte de bytes: arquivo local (modo CLI / inbox em filesystem)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path


class FonteArquivoLocal:
    """Fonte local: le um arquivo do filesystem em chunks."""

    def __init__(self, caminho: Path) -> None:
        if not caminho.is_file():
            raise FileNotFoundError(f"Arquivo nao encontrado: {caminho}")
        self._caminho = caminho

    async def chunks(self, tamanho_chunk: int) -> AsyncIterator[bytes]:
        """Itera sobre o conteudo do arquivo em blocos de ate `tamanho_chunk`."""
        with self._caminho.open("rb") as fp:
            while True:
                pedaco = fp.read(tamanho_chunk)
                if not pedaco:
                    return
                yield pedaco

    async def tamanho_total(self) -> int:
        """Tamanho total em bytes (`Path.stat().st_size`)."""
        return self._caminho.stat().st_size
