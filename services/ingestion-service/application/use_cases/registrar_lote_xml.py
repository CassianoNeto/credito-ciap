"""Caso de uso: registrar um lote de XMLs (1 manifesto = 1 mensagem na fila).

Diferenca para o `RegistrarArquivoUseCase`:
* N arquivos XML do mesmo (cnpj, competencia) sao persistidos individualmente
  no SQLite (cada `Arquivo` continua sendo 1 linha) e agregados num `LoteXml`.
* 1 `JobIngestao` e publicado no Redis Streams com `modo=LOTE` e
  `storage_keys` (tupla de N chaves).
* Idempotencia do lote: `idempotency_key` derivada do manifesto. Se o
  mesmo lote for reenviado, devolve o existente **sem** republicar.
"""

from __future__ import annotations

import hashlib
import logging

from contracts.ingestao.job_ingestao import JobIngestao, ModoJob

from application.dto.ingestao_dto import (
    RegistrarLoteXmlComando,
    RegistrarLoteXmlResultado,
)
from application.ports.fila_publicacao import FilaPublicacao
from application.ports.repositorio import GeradorId, Relogio, RepositorioArquivo, RepositorioLoteXml
from domain.entities.arquivo import Arquivo
from domain.entities.lote_xml import LoteXml
from domain.exceptions.ingestao import ErroDominio
from domain.value_objects.cnpj import CNPJ
from domain.value_objects.competencia import Competencia

logger = logging.getLogger(__name__)


class RegistrarLoteXmlUseCase:
    """Registra um lote de XMLs e publica 1 manifesto na fila."""

    def __init__(
        self,
        *,
        repositorio_arquivo: RepositorioArquivo,
        repositorio_lote: RepositorioLoteXml,
        fila: FilaPublicacao,
        relogio: Relogio,
        gerador_id: GeradorId,
    ) -> None:
        self._repositorio_arquivo = repositorio_arquivo
        self._repositorio_lote = repositorio_lote
        self._fila = fila
        self._relogio = relogio
        self._gerador_id = gerador_id

    async def execute(self, comando: RegistrarLoteXmlComando) -> RegistrarLoteXmlResultado:
        """Persiste os arquivos do lote (se ainda nao persistidos) e publica o manifesto."""
        if not comando.arquivos:
            raise ValueError("comando.arquivos nao pode ser vazio")

        idempotency_key = _calcular_idempotency_key(comando.arquivos)
        cnpj_str = str(comando.cnpj)

        lote_existente = await self._repositorio_lote.obter_por_idempotencia(
            cnpj=cnpj_str,
            competencia=comando.competencia.valor,
            idempotency_key=idempotency_key,
        )
        if lote_existente is not None:
            logger.info(
                "lote XML idempotente detectado",
                extra={
                    "cnpj": cnpj_str,
                    "competencia": comando.competencia.valor,
                    "lote_id": lote_existente.id,
                    "quantidade": lote_existente.quantidade,
                },
            )
            return RegistrarLoteXmlResultado(lote=lote_existente, idempotente=True)

        for arquivo in comando.arquivos:
            await self._repositorio_arquivo.salvar(arquivo)

        lote = LoteXml(
            id=self._gerador_id.novo(),
            cnpj=comando.cnpj,
            competencia=comando.competencia,
            arquivos=comando.arquivos,
            idempotency_key=idempotency_key,
            criado_em=self._relogio.agora(),
        )
        await self._repositorio_lote.salvar(lote)

        storage_keys = tuple(arquivo.storage_key for arquivo in lote.arquivos)
        job = JobIngestao(
            job_id=lote.id,
            cnpj=cnpj_str,
            competencia=comando.competencia.valor,
            tipo=lote.arquivos[0].tipo,
            modo=ModoJob.LOTE,
            idempotency_key=idempotency_key,
            trace_id=lote.id,
            storage_keys=storage_keys,
            publicado_em=self._relogio.agora(),
        )
        try:
            await self._fila.publicar(job)
        except Exception:
            logger.exception(
                "falha ao publicar JobIngestao (lote) no Redis Stream",
                extra={
                    "cnpj": cnpj_str,
                    "competencia": comando.competencia.valor,
                    "lote_id": lote.id,
                    "quantidade": lote.quantidade,
                },
            )

        return RegistrarLoteXmlResultado(lote=lote, idempotente=False)


def _calcular_idempotency_key(arquivos: tuple[Arquivo, ...]) -> str:
    """Hash deterministico do manifesto: sha256 da concatenacao ordenada dos sha256.

    A ordenacao e por `storage_key` para garantir independencia da ordem
    de chegada. Dois manifestos com o mesmo conjunto de arquivos resultam
    no mesmo `idempotency_key`.
    """
    chaves_ordenadas = sorted(arquivo.sha256 for arquivo in arquivos)
    hash_sha = hashlib.sha256()
    for chave in chaves_ordenadas:
        hash_sha.update(chave.encode("ascii"))
        hash_sha.update(b"|")
    return hash_sha.hexdigest()


__all__ = [
    "CNPJ",
    "Competencia",
    "ErroDominio",
    "RegistrarLoteXmlUseCase",
]
