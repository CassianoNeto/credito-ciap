"""Repository SQLite das apuracoes de CIAP.

Implementa o port `RepositorioApuracaoCiap` sobre um arquivo SQLite por
CNPJ. A gravacao e idempotente: reprocessar a mesma competencia faz upsert
do saldo e substitui as parcelas - nunca duplica (regra 01).
"""

from __future__ import annotations

import logging

from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from application.ports.credito import ParcelaApurada
from domain.entities.saldo_ciap import SaldoCiap
from domain.value_objects.competencia import Competencia
from infrastructure.persistence.armazenamento_credito import ArmazenamentoCredito
from infrastructure.persistence.models.parcela_ciap_model import ParcelaCiapModel
from infrastructure.persistence.models.saldo_ciap_model import SaldoCiapModel
from infrastructure.persistence.session import criar_session_factory, sessao_scope

logger = logging.getLogger(__name__)


class SqlAlchemyApuracaoCiapRepository:
    """Persistencia das apuracoes em SQLite, com um arquivo por CNPJ."""

    def __init__(self, armazenamento: ArmazenamentoCredito) -> None:
        self._armazenamento = armazenamento

    async def salvar_saldo(self, saldo: SaldoCiap) -> None:
        """Grava (upsert) o saldo da competencia."""
        engine = await self._armazenamento.engine_para(saldo.cnpj)
        factory = criar_session_factory(engine)

        valores = {
            "cnpj": saldo.cnpj,
            "competencia": str(saldo.competencia),
            "saldo_anterior": saldo.saldo_anterior,
            "entradas": saldo.entradas,
            "estornos": saldo.estornos,
            "perdas": saldo.perdas,
            "saldo_final": saldo.saldo_final,
            "total_parcelas": saldo.total_parcelas,
            "limite_apropriacao": saldo.limite_apropriacao,
            "excedeu_limite": saldo.excedeu_limite,
        }
        statement = sqlite_insert(SaldoCiapModel).values(**valores)
        statement = statement.on_conflict_do_update(
            index_elements=["cnpj", "competencia"],
            set_={chave: statement.excluded[chave] for chave in valores if chave != "cnpj"},
        )

        async with sessao_scope(factory) as sessao:
            await sessao.execute(statement)

    async def salvar_parcelas(self, cnpj: str, parcelas: tuple[ParcelaApurada, ...]) -> None:
        """Substitui as parcelas da competencia pelas informadas."""
        engine = await self._armazenamento.engine_para(cnpj)
        factory = criar_session_factory(engine)
        competencia = str(parcelas[0].competencia) if parcelas else ""

        async with sessao_scope(factory) as sessao:
            if parcelas:
                await sessao.execute(
                    delete(ParcelaCiapModel).where(
                        ParcelaCiapModel.cnpj == cnpj,
                        ParcelaCiapModel.competencia == competencia,
                    )
                )
                await sessao.execute(
                    sqlite_insert(ParcelaCiapModel),
                    [
                        {
                            "cnpj": cnpj,
                            "competencia": str(parcela.competencia),
                            "cod_ind_bem": parcela.codigo,
                            "numero": parcela.numero,
                            "valor": parcela.valor,
                        }
                        for parcela in parcelas
                    ],
                )

    async def obter_saldo(self, *, cnpj: str, competencia: Competencia) -> SaldoCiap | None:
        """Saldo apurado na competencia, ou `None` se nunca apurado."""
        engine = await self._armazenamento.engine_para(cnpj)
        factory = criar_session_factory(engine)

        async with factory() as sessao:
            resultado = await sessao.execute(
                select(SaldoCiapModel).where(
                    SaldoCiapModel.cnpj == cnpj,
                    SaldoCiapModel.competencia == str(competencia),
                )
            )
            modelo = resultado.scalar_one_or_none()

        if modelo is None:
            return None
        return SaldoCiap(
            cnpj=modelo.cnpj,
            competencia=Competencia.de_texto(modelo.competencia),
            saldo_anterior=modelo.saldo_anterior,
            entradas=modelo.entradas,
            estornos=modelo.estornos,
            perdas=modelo.perdas,
            total_parcelas=modelo.total_parcelas,
            limite_apropriacao=modelo.limite_apropriacao,
            excedeu_limite=modelo.excedeu_limite,
        )

    async def listar_parcelas(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[ParcelaApurada, ...]:
        """Parcelas apropriadas no intervalo informado."""
        engine = await self._armazenamento.engine_para(cnpj)
        factory = criar_session_factory(engine)

        async with factory() as sessao:
            resultado = await sessao.execute(
                select(ParcelaCiapModel)
                .where(
                    ParcelaCiapModel.cnpj == cnpj,
                    ParcelaCiapModel.competencia >= str(de),
                    ParcelaCiapModel.competencia <= str(ate),
                )
                .order_by(ParcelaCiapModel.competencia, ParcelaCiapModel.cod_ind_bem)
            )
            modelos = resultado.scalars().all()

        return tuple(
            ParcelaApurada(
                numero=modelo.numero,
                valor=modelo.valor,
                competencia=Competencia.de_texto(modelo.competencia),
                codigo=modelo.cod_ind_bem,
            )
            for modelo in modelos
        )


__all__ = ["SqlAlchemyApuracaoCiapRepository"]
