"""Adapter de `Armazenamento` sobre MinIO (cliente S3-compatible).

Usa `minio-py` (cliente oficial do MinIO). Por ser bloqueante, encapsula
as chamadas em `asyncio.to_thread` para nao bloquear o loop.

A chave canonica e `{cnpj}/{competencia}/{tipo}/{sha256}.{extensao}`.
O bucket e criado on demand se nao existir (idempotente).
"""

from __future__ import annotations

import asyncio
import logging
from io import BytesIO

from minio import Minio
from minio.error import S3Error

logger = logging.getLogger(__name__)


class MinioArmazenamento:
    """Persistencia dos arquivos brutos em MinIO."""

    def __init__(
        self,
        *,
        endpoint: str,
        access_key: str,
        secret_key: str,
        secure: bool = False,
        prefixo_bucket: str = "ciap",
    ) -> None:
        self._cliente = Minio(
            endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure,
        )
        self._prefixo_bucket = prefixo_bucket

    def _nome_bucket(self, cnpj: str) -> str:
        return f"{self._prefixo_bucket}-{cnpj}"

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
        chave = f"{competencia}/{tipo}/{sha256}.{extensao}"
        tamanho = len(conteudo)
        return await self._put_object(
            cnpj=cnpj, chave=chave, dados=BytesIO(conteudo), tamanho=tamanho
        )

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
        seek = getattr(buffer, "seek", None)
        read = getattr(buffer, "read", None)
        if not callable(seek) or not callable(read):
            raise TypeError("buffer deve ser file-like (ter seek e read)")
        seek(0)
        dados = read()
        if not isinstance(dados, (bytes, bytearray)):
            raise TypeError("buffer.read() deve devolver bytes")
        tamanho = len(dados)
        chave = f"{competencia}/{tipo}/{sha256}.{extensao}"
        return await self._put_object(cnpj=cnpj, chave=chave, dados=BytesIO(dados), tamanho=tamanho)

    async def existe(self, *, cnpj: str, chave: str) -> bool:
        """Verifica se a chave existe no bucket do CNPJ."""
        bucket = self._nome_bucket(cnpj)
        try:
            return await asyncio.to_thread(self._cliente.stat_object, bucket, chave) is not None
        except S3Error as exc:
            if exc.code in {"NoSuchKey", "NoSuchBucket"}:
                return False
            raise

    async def _put_object(self, *, cnpj: str, chave: str, dados: BytesIO, tamanho: int) -> str:
        """Coloca o objeto no bucket, criando o bucket se necessario."""
        bucket = self._nome_bucket(cnpj)

        def _op() -> None:
            if not self._cliente.bucket_exists(bucket):
                self._cliente.make_bucket(bucket)
                logger.info("bucket criado", extra={"bucket": bucket})
            self._cliente.put_object(
                bucket,
                chave,
                dados,
                length=tamanho,
                content_type="application/octet-stream",
            )

        await asyncio.to_thread(_op)
        logger.info(
            "arquivo guardado no MinIO",
            extra={"bucket": bucket, "chave": chave, "tamanho_bytes": tamanho},
        )
        return chave
