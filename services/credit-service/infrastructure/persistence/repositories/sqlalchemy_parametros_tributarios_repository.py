"""Repository SQLite dos parametros tributarios versionados.

Implementa o port `RepositorioParametrosTributarios`. Os parametros sao
**catalogo do servico** (dependem de UF e regime, nao da empresa), por isso
vivem em um banco proprio, separado dos arquivos por CNPJ.
"""

from __future__ import annotations

import logging
from datetime import date

from contracts.common.tipos import RegimeTributario
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from domain.value_objects.limite_apropriacao import LimiteApropriacao
from infrastructure.persistence.models.base import Base
from infrastructure.persistence.models.parametro_tributario_model import (
    ParametroTributarioModel,
)
from infrastructure.persistence.session import criar_engine_para_arquivo, criar_session_factory

logger = logging.getLogger(__name__)

TIPO_LIMITE_APROPRIACAO = "limite_apropriacao"


class SqlAlchemyParametrosTributariosRepository:
    """Catalogo de parametros tributarios com vigencia."""

    def __init__(self, caminho_arquivo: str) -> None:
        self._engine = criar_engine_para_arquivo(caminho_arquivo)
        self._factory = criar_session_factory(self._engine)

    async def inicializar(self) -> None:
        """Cria o schema do catalogo de parametros."""
        async with self._engine.begin() as conexao:
            await conexao.run_sync(Base.metadata.create_all)

    async def obter_limite_apropriacao(
        self, *, uf: str, regime: RegimeTributario, data: date
    ) -> LimiteApropriacao | None:
        """Limite vigente na data, ou `None` quando nao ha parametro cadastrado."""
        async with self._factory() as sessao:
            resultado = await sessao.execute(
                select(ParametroTributarioModel).where(
                    ParametroTributarioModel.tipo == TIPO_LIMITE_APROPRIACAO,
                    ParametroTributarioModel.uf == uf,
                    ParametroTributarioModel.regime == regime.value,
                    ParametroTributarioModel.vigencia_inicio <= data,
                )
            )
            modelos = resultado.scalars().all()

        vigentes = [
            modelo
            for modelo in modelos
            if modelo.vigencia_fim is None or modelo.vigencia_fim >= data
        ]
        if not vigentes:
            return None

        # Vigencia mais recente vence: o parametro novo substitui o antigo.
        modelo = max(vigentes, key=lambda item: item.vigencia_inicio)
        return LimiteApropriacao(
            uf=modelo.uf,
            regime=RegimeTributario(modelo.regime),
            valor=modelo.valor,
            vigencia_inicio=modelo.vigencia_inicio,
            vigencia_fim=modelo.vigencia_fim,
            meses_apropriacao=modelo.meses_apropriacao,
            fundamento_legal=modelo.fundamento_legal,
        )

    async def registrar(self, parametro: LimiteApropriacao) -> None:
        """Cadastra (upsert) um limite de apropriacao."""
        async with self._factory() as sessao:
            await sessao.execute(
                sqlite_insert(ParametroTributarioModel)
                .values(
                    tipo=TIPO_LIMITE_APROPRIACAO,
                    uf=parametro.uf,
                    regime=parametro.regime.value,
                    valor=parametro.valor,
                    meses_apropriacao=parametro.meses_apropriacao,
                    vigencia_inicio=parametro.vigencia_inicio,
                    vigencia_fim=parametro.vigencia_fim,
                    fundamento_legal=parametro.fundamento_legal,
                )
                .on_conflict_do_update(
                    index_elements=["tipo", "uf", "regime", "vigencia_inicio"],
                    set_={
                        "valor": parametro.valor,
                        "meses_apropriacao": parametro.meses_apropriacao,
                        "vigencia_fim": parametro.vigencia_fim,
                        "fundamento_legal": parametro.fundamento_legal,
                    },
                )
            )
            await sessao.commit()

    async def encerrar(self) -> None:
        """Fecha o engine do catalogo."""
        await self._engine.dispose()


__all__ = ["SqlAlchemyParametrosTributariosRepository"]
