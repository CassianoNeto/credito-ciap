"""Port de armazenamento (MinIO / S3-compatible)."""

from __future__ import annotations

from typing import Protocol


class Armazenamento(Protocol):
    """Persistencia dos arquivos brutos em object storage (MinIO).

    A chave e canonica e deterministica: `{cnpj}/{competencia}/{tipo}/{sha256}.{ext}`.
    """

    async def guardar(
        self,
        *,
        cnpj: str,
        competencia: str,
        tipo: str,
        extensao: str,
        sha256: str,
        conteudo: bytes,
    ) -> str:
        """Guarda o conteudo no bucket do CNPJ e devolve a chave canonica."""
        ...

    async def guardar_de_buffer(
        self,
        *,
        cnpj: str,
        competencia: str,
        tipo: str,
        extensao: str,
        sha256: str,
        buffer: object,
    ) -> str:
        """Guarda o conteudo a partir de um file-like (e.g. `SpooledTemporaryFile`).

        A implementacao fara `seek(0)` no buffer antes de ler. Devolve a chave.
        """
        ...

    async def existe(self, *, cnpj: str, chave: str) -> bool:
        """Verifica se a chave existe no bucket do CNPJ."""
        ...
