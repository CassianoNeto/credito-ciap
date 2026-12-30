"""Caso de uso: registrar o upload de um arquivo (SPED ou XML).

Pipeline (uma unica transacao logica):
1. Validar tamanho total conhecido (rejeitar cedo se passar do limite).
2. Consumir os bytes em streaming, calcular SHA-256 e materializar no
   `SpooledTemporaryFile` (ate 10 MB em memoria, despeja no disco depois).
3. Validar o formato minimo (SPED `|0000|` ou raiz XML conhecida).
4. Verificar idempotencia: se o arquivo ja existe (mesmo cnpj+competencia+
   tipo+sha256), devolver o existente **sem** republicar na fila.
5. Persistir o arquivo no SQLite (status RECEBIDO).
6. Subir os bytes ao MinIO. Em falha, rollback do SQLite + raise.
7. Atualizar o status para VALIDADO.
8. Publicar o `JobIngestao` no Redis Streams (modo INDIVIDUAL para SPED
   ou XML unico). Falha aqui e **logada**, nao quebra o upload: o worker
   descobre via scan de arquivos pendentes.
9. Devolver o arquivo persistido.
"""

from __future__ import annotations

import logging

from contracts.ingestao.arquivo import StatusArquivo, TipoArquivo
from contracts.ingestao.job_ingestao import JobIngestao, ModoJob

from application.dto.ingestao_dto import RegistrarArquivoComando, RegistrarArquivoResultado
from application.ports.armazenamento import Armazenamento
from application.ports.fila_publicacao import FilaPublicacao
from application.ports.fonte_arquivo import FonteArquivo
from application.ports.rate_limit import RateLimit
from application.ports.repositorio import GeradorId, Relogio, RepositorioArquivo
from application.ports.validador_empresa import ValidadorEmpresa
from domain.entities.arquivo import Arquivo
from domain.exceptions.ingestao import (
    ArquivoMuitoGrande,
    DestinoIndisponivel,
    EmpresaNaoCadastrada,
    ErroDominio,
    FormatoArquivoInvalido,
)
from domain.services.limites_upload import (
    EXTENSAO_POR_TIPO,
    TAMANHO_MAXIMO_BYTES,
)
from domain.services.stream_hash import consumir
from domain.services.validador_formato import validar_formato

logger = logging.getLogger(__name__)


class RegistrarArquivoUseCase:
    """Registra o upload de um arquivo individual (SPED ou XML)."""

    def __init__(
        self,
        *,
        repositorio: RepositorioArquivo,
        armazenamento: Armazenamento,
        fila: FilaPublicacao,
        validador_empresa: ValidadorEmpresa,
        rate_limit: RateLimit,
        relogio: Relogio,
        gerador_id: GeradorId,
        limite_bytes: int = TAMANHO_MAXIMO_BYTES,
    ) -> None:
        self._repositorio = repositorio
        self._armazenamento = armazenamento
        self._fila = fila
        self._validador_empresa = validador_empresa
        self._rate_limit = rate_limit
        self._relogio = relogio
        self._gerador_id = gerador_id
        self._limite_bytes = limite_bytes

    async def execute(
        self,
        comando: RegistrarArquivoComando,
        *,
        fonte: FonteArquivo,
    ) -> RegistrarArquivoResultado:
        """Executa o pipeline completo de upload."""
        cnpj_str = str(comando.cnpj)
        await self._validar_empresa(cnpj_str)

        if not await self._rate_limit.permitido(cnpj_str):
            from domain.exceptions.ingestao import RateLimitExcedido
            from domain.services.limites_upload import (
                ARQUIVOS_POR_JANELA_POR_CNPJ,
                JANELA_RATE_LIMIT_SEGUNDOS,
            )

            raise RateLimitExcedido(
                cnpj_str,
                limite=ARQUIVOS_POR_JANELA_POR_CNPJ,
                janela_segundos=JANELA_RATE_LIMIT_SEGUNDOS,
            )

        tamanho_anunciado = await fonte.tamanho_total()
        if tamanho_anunciado is not None and tamanho_anunciado > self._limite_bytes:
            raise ArquivoMuitoGrande(tamanho_anunciado, self._limite_bytes)

        resultado_stream = await consumir(
            fonte.chunks(tamanho_chunk=1024 * 1024),
            limite_bytes=self._limite_bytes,
        )
        try:
            arquivo_existente = await self._repositorio.obter_por_idempotencia(
                cnpj=cnpj_str,
                competencia=comando.competencia.valor,
                tipo=comando.tipo.value,
                sha256=resultado_stream.sha256,
            )
            if arquivo_existente is not None:
                logger.info(
                    "upload idempotente detectado",
                    extra={
                        "cnpj": cnpj_str,
                        "competencia": comando.competencia.valor,
                        "tipo": comando.tipo.value,
                        "arquivo_id": arquivo_existente.id,
                        "sha256": resultado_stream.sha256,
                    },
                )
                return RegistrarArquivoResultado(arquivo=arquivo_existente, idempotente=True)

            try:
                validar_formato(comando.tipo, resultado_stream.buffer.read())
            finally:
                resultado_stream.buffer.seek(0)

            arquivo = self._criar_entidade(
                comando=comando,
                sha256=resultado_stream.sha256,
                tamanho_bytes=resultado_stream.tamanho_bytes,
            )
            await self._repositorio.salvar(arquivo)

            try:
                storage_key = await self._armazenamento.guardar_de_buffer(
                    cnpj=cnpj_str,
                    competencia=comando.competencia.valor,
                    tipo=comando.tipo.value,
                    extensao=EXTENSAO_POR_TIPO[comando.tipo],
                    sha256=resultado_stream.sha256,
                    buffer=resultado_stream.buffer,
                )
            except Exception as exc:
                logger.exception(
                    "falha ao guardar arquivo no MinIO",
                    extra={
                        "cnpj": cnpj_str,
                        "competencia": comando.competencia.valor,
                        "tipo": comando.tipo.value,
                        "arquivo_id": arquivo.id,
                    },
                )
                raise DestinoIndisponivel("guardar arquivo no MinIO", str(exc)) from exc

            arquivo = arquivo.com_status(
                StatusArquivo.VALIDADO,
                atualizado_em=self._relogio.agora(),
            )
            await self._repositorio.salvar(arquivo)

            await self._publicar_job_individual(arquivo, storage_key)

            await self._rate_limit.registrar(cnpj_str)

            return RegistrarArquivoResultado(arquivo=arquivo, idempotente=False)
        finally:
            resultado_stream.buffer.close()

    def _criar_entidade(
        self,
        *,
        comando: RegistrarArquivoComando,
        sha256: str,
        tamanho_bytes: int,
    ) -> Arquivo:
        """Constroi a entidade Arquivo no estado RECEBIDO com storage_key deterministica."""
        extensao = EXTENSAO_POR_TIPO[comando.tipo]
        storage_key = self._montar_storage_key(
            cnpj=str(comando.cnpj),
            competencia=comando.competencia.valor,
            tipo=comando.tipo,
            extensao=extensao,
            sha256=sha256,
        )
        return Arquivo(
            id=self._gerador_id.novo(),
            cnpj=comando.cnpj,
            tipo=comando.tipo,
            competencia=comando.competencia,
            nome_original=comando.nome_original,
            storage_key=storage_key,
            sha256=sha256,
            tamanho_bytes=tamanho_bytes,
            status=StatusArquivo.RECEBIDO,
            tentativas=0,
            criado_em=self._relogio.agora(),
        )

    @staticmethod
    def _montar_storage_key(
        *,
        cnpj: str,
        competencia: str,
        tipo: TipoArquivo,
        extensao: str,
        sha256: str,
    ) -> str:
        """Monta a chave canonica `{cnpj}/{competencia}/{tipo}/{sha256}.{ext}`."""
        return f"{cnpj}/{competencia}/{tipo.value}/{sha256}.{extensao}"

    async def _validar_empresa(self, cnpj_str: str) -> None:
        if not await self._validador_empresa.empresa_existe(cnpj_str):
            raise EmpresaNaoCadastrada(cnpj_str)

    async def _publicar_job_individual(self, arquivo: Arquivo, storage_key: str) -> None:
        job = JobIngestao(
            job_id=arquivo.id,
            cnpj=str(arquivo.cnpj),
            competencia=arquivo.competencia.valor,
            tipo=arquivo.tipo,
            modo=ModoJob.INDIVIDUAL,
            idempotency_key=arquivo.sha256,
            trace_id=arquivo.id,
            storage_keys=(storage_key,),
            publicado_em=self._relogio.agora(),
        )
        try:
            await self._fila.publicar(job)
        except Exception:
            logger.exception(
                "falha ao publicar JobIngestao no Redis Stream",
                extra={
                    "cnpj": str(arquivo.cnpj),
                    "competencia": arquivo.competencia.valor,
                    "arquivo_id": arquivo.id,
                },
            )


__all__ = ["ErroDominio", "FormatoArquivoInvalido", "RegistrarArquivoUseCase"]
