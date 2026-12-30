"""Implementacao do port `RepositorioLoteXml` sobre SQLAlchemy."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from domain.entities.arquivo import Arquivo
from domain.entities.lote_xml import LoteXml
from domain.value_objects.cnpj import CNPJ
from domain.value_objects.competencia import Competencia
from infrastructure.persistence.models.lote_xml_model import LoteXmlItemModel, LoteXmlModel

logger = logging.getLogger(__name__)


class SqlAlchemyLoteXmlRepository:
    """Repository de lotes XML.

    `salvar` e transacional: persiste o lote e seus itens em **uma** sessao.
    O `obter_por_id` devolve o lote **sem** os arquivos (apenas metadados).
    Os arquivos sao carregados por `RepositorioArquivo.listar_por_lote`
    no caso de uso de consulta.
    """

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def obter_por_id(self, lote_id: str) -> LoteXml | None:
        async with self._session_factory() as sessao:
            modelo = await sessao.get(LoteXmlModel, lote_id)
            if modelo is None:
                return None
            arquivos = await self._carregar_arquivos(sessao, lote_id)
            return self._para_entidade(modelo, arquivos)

    async def obter_por_idempotencia(
        self,
        *,
        cnpj: str,
        competencia: str,
        idempotency_key: str,
    ) -> LoteXml | None:
        async with self._session_factory() as sessao:
            statement = select(LoteXmlModel).where(
                LoteXmlModel.cnpj == cnpj,
                LoteXmlModel.competencia == competencia,
                LoteXmlModel.idempotency_key == idempotency_key,
            )
            modelo = (await sessao.execute(statement)).scalar_one_or_none()
            if modelo is None:
                return None
            arquivos = await self._carregar_arquivos(sessao, modelo.id)
            return self._para_entidade(modelo, arquivos)

    async def salvar(self, lote: LoteXml) -> None:
        async with self._session_factory() as sessao:
            try:
                modelo = await sessao.get(LoteXmlModel, lote.id)
                if modelo is None:
                    sessao.add(self._para_modelo(lote))
                else:
                    self._aplicar_modelo(lote, modelo)

                # Substitui os itens do lote (idempotente).
                stmt_delete = select(LoteXmlItemModel).where(LoteXmlItemModel.lote_id == lote.id)
                itens_antigos = (await sessao.execute(stmt_delete)).scalars().all()
                for item in itens_antigos:
                    await sessao.delete(item)

                for posicao, arquivo in enumerate(lote.arquivos):
                    sessao.add(
                        LoteXmlItemModel(
                            lote_id=lote.id,
                            arquivo_id=arquivo.id,
                            posicao=posicao,
                        )
                    )

                await sessao.commit()
            except Exception:
                await sessao.rollback()
                raise

    @staticmethod
    async def _carregar_arquivos(sessao: AsyncSession, lote_id: str) -> tuple[Arquivo, ...]:
        """Carrega os arquivos do lote na ordem do manifesto via join direto."""
        from infrastructure.persistence.models.arquivo_model import ArquivoModel
        from infrastructure.persistence.repositories.sqlalchemy_arquivo_repository import (
            SqlAlchemyArquivoRepository,
        )

        statement = (
            select(ArquivoModel)
            .join(LoteXmlItemModel, LoteXmlItemModel.arquivo_id == ArquivoModel.id)
            .where(LoteXmlItemModel.lote_id == lote_id)
            .order_by(LoteXmlItemModel.posicao)
        )
        modelos = (await sessao.execute(statement)).scalars().all()
        return tuple(SqlAlchemyArquivoRepository._para_entidade(m) for m in modelos)

    @staticmethod
    def _para_modelo(lote: LoteXml) -> LoteXmlModel:
        return LoteXmlModel(
            id=lote.id,
            cnpj=str(lote.cnpj),
            competencia=lote.competencia.valor,
            quantidade=lote.quantidade,
            idempotency_key=lote.idempotency_key,
            criado_em=lote.criado_em,
        )

    @staticmethod
    def _aplicar_modelo(lote: LoteXml, modelo: LoteXmlModel) -> None:
        modelo.cnpj = str(lote.cnpj)
        modelo.competencia = lote.competencia.valor
        modelo.quantidade = lote.quantidade
        modelo.idempotency_key = lote.idempotency_key
        modelo.criado_em = lote.criado_em

    @staticmethod
    def _para_entidade(modelo: LoteXmlModel, arquivos: tuple[Arquivo, ...]) -> LoteXml:
        return LoteXml(
            id=modelo.id,
            cnpj=CNPJ(modelo.cnpj),
            competencia=Competencia.de_string(modelo.competencia),
            arquivos=arquivos,
            idempotency_key=modelo.idempotency_key,
            criado_em=modelo.criado_em,
        )
