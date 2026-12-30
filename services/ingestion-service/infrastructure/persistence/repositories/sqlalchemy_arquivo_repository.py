"""Implementacao do port `RepositorioArquivo` sobre SQLAlchemy.

Satisfaz o port por duck typing estrutural (ADR-001). Nao herda de
`typing.Protocol` - a conformidade e verificada por mypy.

Os PRAGMAs (WAL, foreign_keys, busy_timeout) sao aplicados na conexao
em `infrastructure.persistence.session.criar_engine`.
"""

from __future__ import annotations

import logging

from contracts.ingestao.arquivo import StatusArquivo, TipoArquivo
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from domain.entities.arquivo import Arquivo
from domain.value_objects.cnpj import CNPJ
from domain.value_objects.competencia import Competencia
from infrastructure.persistence.models.arquivo_model import ArquivoModel

logger = logging.getLogger(__name__)


class SqlAlchemyArquivoRepository:
    """Repository de arquivos persistido em SQLite (ou Postgres, no caminho de migracao)."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def obter_por_id(self, arquivo_id: str) -> Arquivo | None:
        async with self._session_factory() as sessao:
            modelo = await sessao.get(ArquivoModel, arquivo_id)
            return self._para_entidade(modelo) if modelo else None

    async def obter_por_idempotencia(
        self,
        *,
        cnpj: str,
        competencia: str,
        tipo: str,
        sha256: str,
    ) -> Arquivo | None:
        async with self._session_factory() as sessao:
            statement = select(ArquivoModel).where(
                ArquivoModel.cnpj == cnpj,
                ArquivoModel.competencia == competencia,
                ArquivoModel.tipo == tipo,
                ArquivoModel.sha256 == sha256,
            )
            modelo = (await sessao.execute(statement)).scalar_one_or_none()
            return self._para_entidade(modelo) if modelo else None

    async def salvar(self, arquivo: Arquivo) -> None:
        async with self._session_factory() as sessao:
            try:
                modelo = await sessao.get(ArquivoModel, arquivo.id)
                if modelo is None:
                    sessao.add(self._para_modelo(arquivo))
                else:
                    self._aplicar_modelo(arquivo, modelo)
                await sessao.commit()
            except Exception:
                await sessao.rollback()
                raise

    async def listar_por_lote(self, lote_id: str) -> tuple[Arquivo, ...]:
        from infrastructure.persistence.models.lote_xml_model import LoteXmlItemModel

        async with self._session_factory() as sessao:
            statement = (
                select(ArquivoModel)
                .join(LoteXmlItemModel, LoteXmlItemModel.arquivo_id == ArquivoModel.id)
                .where(LoteXmlItemModel.lote_id == lote_id)
                .order_by(LoteXmlItemModel.posicao)
            )
            modelos = (await sessao.execute(statement)).scalars().all()
            return tuple(self._para_entidade(m) for m in modelos)

    @staticmethod
    def _para_modelo(arquivo: Arquivo) -> ArquivoModel:
        return ArquivoModel(
            id=arquivo.id,
            cnpj=str(arquivo.cnpj),
            tipo=arquivo.tipo.value,
            competencia=arquivo.competencia.valor,
            nome_original=arquivo.nome_original,
            storage_key=arquivo.storage_key,
            sha256=arquivo.sha256,
            tamanho_bytes=arquivo.tamanho_bytes,
            status=arquivo.status.value,
            tentativas=arquivo.tentativas,
            erro_texto=arquivo.erro_texto,
            criado_em=arquivo.criado_em if arquivo.criado_em is not None else None,
            processado_em=arquivo.processado_em,
        )

    @staticmethod
    def _aplicar_modelo(arquivo: Arquivo, modelo: ArquivoModel) -> None:
        modelo.cnpj = str(arquivo.cnpj)
        modelo.tipo = arquivo.tipo.value
        modelo.competencia = arquivo.competencia.valor
        modelo.nome_original = arquivo.nome_original
        modelo.storage_key = arquivo.storage_key
        modelo.sha256 = arquivo.sha256
        modelo.tamanho_bytes = arquivo.tamanho_bytes
        modelo.status = arquivo.status.value
        modelo.tentativas = arquivo.tentativas
        modelo.erro_texto = arquivo.erro_texto
        modelo.criado_em = arquivo.criado_em if arquivo.criado_em is not None else modelo.criado_em
        modelo.processado_em = arquivo.processado_em

    @staticmethod
    def _para_entidade(modelo: ArquivoModel) -> Arquivo:
        return Arquivo(
            id=modelo.id,
            cnpj=CNPJ(modelo.cnpj),
            tipo=TipoArquivo(modelo.tipo),
            competencia=Competencia.de_string(modelo.competencia),
            nome_original=modelo.nome_original,
            storage_key=modelo.storage_key,
            sha256=modelo.sha256,
            tamanho_bytes=modelo.tamanho_bytes,
            status=StatusArquivo(modelo.status),
            tentativas=modelo.tentativas,
            erro_texto=modelo.erro_texto,
            criado_em=modelo.criado_em,
            processado_em=modelo.processado_em,
        )
