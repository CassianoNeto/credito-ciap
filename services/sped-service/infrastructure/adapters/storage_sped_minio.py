"""Adapter de `BuscadorBytesArquivo` sobre MinIO (S3-compatible).

O sped-service recebe apenas o `storage_key` publicado pelo
`ingestion-service` no `JobIngestao`. Este adapter baixa os bytes do
bucket `ciap-{cnpj}` no MinIO para que o caso de uso possa parsear o
arquivo sem conhecer o backend de armazenamento.

A chave canonica do MinIO (definida pelo ingestion-service) tem o
formato `{competencia}/{tipo}/{sha256}.{extensao}`. O bucket e
resolvido por CNPJ (regra do Spec 01).
"""

from __future__ import annotations

import asyncio
import logging

from minio import Minio
from minio.error import S3Error

from application.ports.repositorio import BuscadorBytesArquivo
from domain.exceptions.sped import ArquivoSpedNaoEncontrado

logger = logging.getLogger(__name__)


class MinioStorageSped(BuscadorBytesArquivo):
    """Busca os bytes brutos do arquivo SPED no MinIO por CNPJ + chave."""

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
        """Bucket canonico do CNPJ (regra do Spec 01)."""
        return f"{self._prefixo_bucket}-{cnpj}"

    async def obter(self, cnpj: str, chave: str) -> bytes:
        """Baixa os bytes do arquivo no bucket do CNPJ.

        Erros:
        * `ArquivoSpedNaoEncontrado` quando o bucket ou a chave nao existem.
        * Excecao do MinIO para outros erros de I/O (propagada para o
          handler global traduzir em 502).
        """
        bucket = self._nome_bucket(cnpj)

        def _op() -> bytes:
            resposta = self._cliente.get_object(bucket, chave)
            try:
                return resposta.read()
            finally:
                resposta.close()
                resposta.release_conn()

        try:
            dados = await asyncio.to_thread(_op)
        except S3Error as exc:
            if exc.code in {"NoSuchKey", "NoSuchBucket"}:
                logger.info(
                    "arquivo SPED nao encontrado no storage",
                    extra={"cnpj": cnpj, "chave": chave, "bucket": bucket, "codigo": exc.code},
                )
                raise ArquivoSpedNaoEncontrado(cnpj=cnpj, chave=chave) from exc
            raise

        logger.info(
            "arquivo SPED obtido do storage",
            extra={
                "cnpj": cnpj,
                "chave": chave,
                "bucket": bucket,
                "tamanho_bytes": len(dados),
            },
        )
        return dados


__all__ = ["MinioStorageSped"]
