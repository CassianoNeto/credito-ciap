"""Port de leitura de bytes - abstrai a fonte (HTTP upload ou filesystem)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol


class FonteArquivo(Protocol):
    """Fonte de bytes para o caso de uso `RegistrarArquivo`.

    Duas implementacoes concretas:
    * `FonteUploadHttp`: recebe o `UploadFile` do FastAPI (multipart).
    * `FonteArquivoLocal`: recebe um `pathlib.Path` (modo CLI/inbox).

    A fonte **deve** produzir chunks do tamanho que quiser; o caso de uso
    aplica o limite de tamanho do arquivo **durante** a iteracao.
    """

    def chunks(self, tamanho_chunk: int) -> AsyncIterator[bytes]:
        """Async generator que produz os bytes do arquivo em blocos de ate `tamanho_chunk`.

        O retorno ja e o `AsyncIterator` - o caller usa `async for` diretamente,
        sem `await` previo.
        """
        ...

    async def tamanho_total(self) -> int | None:
        """Tamanho total conhecido (e.g. `Content-Length` ou `Path.stat().st_size`).

        Devolve `None` quando a fonte nao conhece o total de antemao.
        """
        ...
