"""Hash e buffer em streaming para arquivos grandes.

`consumir` itera sobre um `AsyncIterator[bytes]`, calcula o SHA-256 em
streaming (sem carregar o arquivo inteiro em memoria) e escreve os bytes
em um `SpooledTemporaryFile` que vive em memoria ate o limite configurado
e despeja para o disco automaticamente depois.

A funcao respeita o `limite_bytes`: se o stream exceder, interrompe a
leitura e levanta `ArquivoMuitoGrande` - o caller e o caso de uso, que
entao traduz para `413`.
"""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator
from dataclasses import dataclass
from tempfile import SpooledTemporaryFile

from domain.exceptions.ingestao import ArquivoMuitoGrande
from domain.services.limites_upload import LIMITE_SPOOL_MEMORIA_BYTES


@dataclass(eq=False)
class ResultadoStream:
    """Resultado de `consumir`: buffer + sha256 + tamanho total.

    Nao e `frozen=True` porque `SpooledTemporaryFile` nao e hashable. O
    contrato e usar `buffer` uma unica vez (enviar para o MinIO) e descartar.
    """

    buffer: SpooledTemporaryFile[bytes]
    sha256: str
    tamanho_bytes: int


async def consumir(
    chunks: AsyncIterator[bytes],
    *,
    limite_bytes: int,
    limite_spool: int = LIMITE_SPOOL_MEMORIA_BYTES,
) -> ResultadoStream:
    """Consome o stream ate o fim ou ate `limite_bytes`.

    Pre-condicoes:
    * `chunks` produz blocos de bytes (e.g. `UploadFile.read(chunk_size)`
      ou leitura de arquivo local).
    * `limite_bytes` e o teto absoluto. A leitura aborta ao alcancar.

    Pos-condicoes:
    * O `buffer` retornado esta posicionado no inicio (`seek(0)`) e
      pronto para `put_object` no MinIO.
    * `sha256` e a representacao hexadecimal em lowercase.
    * O `buffer` e entregue **aberto** - o caller deve fecha-lo apos o uso.
    """
    hash_sha = hashlib.sha256()
    # `buffer` e devolvido aberto para o caller (upload para o MinIO); o
    # caller e responsavel por fecha-lo. Por isso nao usamos `with`.
    buffer = SpooledTemporaryFile(max_size=limite_spool)  # noqa: SIM115
    total = 0

    try:
        async for pedaco in chunks:
            if not pedaco:
                continue
            total += len(pedaco)
            if total > limite_bytes:
                buffer.close()
                raise ArquivoMuitoGrande(total, limite_bytes)
            hash_sha.update(pedaco)
            buffer.write(pedaco)
        if total == 0:
            buffer.close()
            raise ArquivoMuitoGrande(0, limite_bytes)
    except Exception:
        buffer.close()
        raise

    buffer.seek(0)
    return ResultadoStream(buffer=buffer, sha256=hash_sha.hexdigest(), tamanho_bytes=total)
