"""Implementacao do port `RepositorioRegistrosSped` sobre SQLite (1 arquivo por CNPJ).

Cada CNPJ tem seu proprio arquivo `sped-{cnpj}.sqlite`, o que elimina
contencao de escrita entre empresas por construcao (regra do Spec 02).

O `flush` grava o lote inteiro em **uma transacao**, usando upsert
(`INSERT ... ON CONFLICT DO UPDATE`) nas tabelas de chave natural. O
upsert usa o namespace `excluded` do proprio statement, para que cada
linha conflitante receba **os seus** valores (e nao os da primeira linha
do lote).

As tabelas `ciap_saldo` e `bem_movimento` usam PK autoincrement (o layout
EFD nao garante identificador natural entre linhas do mesmo tipo) - a
idempotencia delas vem do port `limpar_competencia`, que apaga a
competencia antes do reprocessamento.
"""

from __future__ import annotations

import hashlib
import logging

from contracts.sped.registros import RegistroC100
from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from application.dto.sped_dto import (
    BemCadastroResumo,
    BemMovimentoResumo,
    CiapSaldoResumo,
    LotePersistenciaSped,
)
from application.ports.repositorio import Relogio, RepositorioRegistrosSped
from infrastructure.adapters.sqlite_armazenamento_sped import SqliteArmazenamentoSped
from infrastructure.persistence.models import (
    BemCadastroModel,
    BemComponenteModel,
    BemMovimentoModel,
    CiapSaldoModel,
    Empresa0000Model,
    NotaEntradaItemModel,
    NotaEntradaModel,
    VinculoBemNfeModel,
)
from infrastructure.persistence.models.base import Base
from infrastructure.persistence.session import criar_session_factory

logger = logging.getLogger(__name__)


class SqlAlchemyRegistrosSpedRepository(RepositorioRegistrosSped):
    """Persistencia dos registros do SPED em SQLite, um arquivo por CNPJ.

    O schema e criado sob demanda na primeira operacao de cada CNPJ
    (`Base.metadata.create_all`), evitando dependencia de Alembic para
    os bancos por CNPJ - que nascem e morrem com a empresa.
    """

    def __init__(self, armazenamento: SqliteArmazenamentoSped, relogio: Relogio) -> None:
        self._armazenamento = armazenamento
        self._relogio = relogio
        self._schemas_criados: set[str] = set()

    async def flush(self, cnpj: str, competencia: str, lote: LotePersistenciaSped) -> int:
        """Persiste o lote em uma unica transacao e devolve o total de registros."""
        if lote.vazio():
            return 0

        sessao = await self._abrir_sessao(cnpj)
        try:
            total = 0
            total += await self._gravar_0000(sessao, cnpj, competencia, lote)
            total += await self._gravar_bens(sessao, cnpj, lote)
            total += await self._gravar_componentes(sessao, cnpj, lote)
            total += await self._gravar_saldos(sessao, cnpj, competencia, lote)
            total += await self._gravar_movimentos(sessao, cnpj, competencia, lote)
            total += await self._gravar_vinculos(sessao, cnpj, competencia, lote)
            total += await self._gravar_notas(sessao, cnpj, competencia, lote)
            total += await self._gravar_itens_nota(sessao, cnpj, competencia, lote)
            await sessao.commit()
        except Exception:
            await sessao.rollback()
            logger.exception(
                "falha ao persistir lote SPED",
                extra={"cnpj": cnpj, "competencia": competencia},
            )
            raise
        finally:
            await sessao.close()
        return total

    async def limpar_competencia(self, cnpj: str, competencia: str) -> int:
        """Remove todos os registros de uma competencia (para reprocessamento).

        Afeta as tabelas vinculadas a competencia: saldos CIAP, movimentos,
        vinculos, notas e itens de nota. O catalogo de bens (0300/0305)
        e **preservado** - o cadastro do bem e permanente.
        """
        sessao = await self._abrir_sessao(cnpj)
        try:
            removidos = 0
            for modelo in (
                NotaEntradaItemModel,
                NotaEntradaModel,
                VinculoBemNfeModel,
                BemMovimentoModel,
                CiapSaldoModel,
            ):
                resultado = await sessao.execute(
                    delete(modelo).where(
                        modelo.cnpj == cnpj,
                        modelo.competencia == competencia,
                    )
                )
                removidos += resultado.rowcount or 0
            await sessao.commit()
        except Exception:
            await sessao.rollback()
            logger.exception(
                "falha ao limpar competencia",
                extra={"cnpj": cnpj, "competencia": competencia},
            )
            raise
        finally:
            await sessao.close()
        return removidos

    async def listar_bens(self, cnpj: str, _competencia: str) -> tuple[BemCadastroResumo, ...]:
        """Lista os bens cadastrados (0300) do CNPJ.

        O cadastro do bem e **permanente**: vale para todas as
        competencias, por isso `competencia` nao participa do filtro.
        """
        sessao = await self._abrir_sessao(cnpj)
        try:
            statement = select(BemCadastroModel).where(BemCadastroModel.cnpj == cnpj)
            modelos = (await sessao.execute(statement)).scalars().all()
            return tuple(
                BemCadastroResumo(
                    cod_ind_bem=m.cod_item,
                    descr_item=m.descr_item,
                    tip_item=m.tip_item,
                    ncm=m.ncm,
                    vl_item=str(m.vl_item),
                )
                for m in modelos
            )
        finally:
            await sessao.close()

    async def listar_movimentos(
        self, cnpj: str, competencia: str
    ) -> tuple[BemMovimentoResumo, ...]:
        """Lista os movimentos (G125) da competencia."""
        sessao = await self._abrir_sessao(cnpj)
        try:
            statement = (
                select(BemMovimentoModel)
                .where(
                    BemMovimentoModel.cnpj == cnpj,
                    BemMovimentoModel.competencia == competencia,
                )
                .order_by(BemMovimentoModel.id)
            )
            modelos = (await sessao.execute(statement)).scalars().all()
            return tuple(
                BemMovimentoResumo(
                    cod_ind_bem=m.cod_ind_bem,
                    tipo_mov=m.tipo_mov,
                    dt_mov=m.dt_mov,
                    vl_imob_icms_op=str(m.vl_imob_icms_op),
                )
                for m in modelos
            )
        finally:
            await sessao.close()

    async def listar_saldos_ciap(self, cnpj: str, competencia: str) -> tuple[CiapSaldoResumo, ...]:
        """Lista os saldos CIAP (G110) da competencia."""
        sessao = await self._abrir_sessao(cnpj)
        try:
            statement = (
                select(CiapSaldoModel)
                .where(
                    CiapSaldoModel.cnpj == cnpj,
                    CiapSaldoModel.competencia == competencia,
                )
                .order_by(CiapSaldoModel.id)
            )
            modelos = (await sessao.execute(statement)).scalars().all()
            return tuple(
                CiapSaldoResumo(
                    competencia=m.competencia,
                    vl_bc_tot=str(m.vl_bc_tot),
                    vl_icms=str(m.vl_icms),
                    cod_pis=m.cod_pis,
                    cod_cofins=m.cod_cofins,
                )
                for m in modelos
            )
        finally:
            await sessao.close()

    async def _abrir_sessao(self, cnpj: str) -> AsyncSession:
        """Abre uma sessao no banco do CNPJ, criando o schema se necessario."""
        engine = await self._armazenamento.cache.obter(cnpj)
        await self._garantir_schema(engine, cnpj)
        fabrica = criar_session_factory(engine)
        return fabrica()

    async def _garantir_schema(self, engine: AsyncEngine, cnpj: str) -> None:
        """Cria as tabelas na primeira operacao do CNPJ."""
        if cnpj in self._schemas_criados:
            return
        async with engine.begin() as conexao:
            await conexao.run_sync(Base.metadata.create_all)
        self._schemas_criados.add(cnpj)
        logger.debug("schema SPED criado", extra={"cnpj": cnpj})

    async def _gravar_0000(
        self,
        sessao: AsyncSession,
        cnpj: str,
        competencia: str,
        lote: LotePersistenciaSped,
    ) -> int:
        """Grava o cabecalho 0000 (upsert por cnpj + competencia)."""
        if not lote.registros_0000:
            return 0
        agora = self._relogio.agora()
        valores = [
            {
                "cnpj": cnpj,
                "competencia": competencia,
                "cnpj_arquivo": r.cnpj,
                "ie": r.ie,
                "dt_ini": r.dt_ini,
                "dt_fim": r.dt_fim,
                "cod_fin": r.cod_fin,
                "uf": r.uf,
                "processado_em": agora,
                "linha_arquivo": 1,
            }
            for r in lote.registros_0000
        ]
        stmt = sqlite_insert(Empresa0000Model).values(valores)
        await sessao.execute(
            stmt.on_conflict_do_update(
                index_elements=["cnpj", "competencia"],
                set_={
                    "cnpj_arquivo": stmt.excluded.cnpj_arquivo,
                    "ie": stmt.excluded.ie,
                    "dt_ini": stmt.excluded.dt_ini,
                    "dt_fim": stmt.excluded.dt_fim,
                    "cod_fin": stmt.excluded.cod_fin,
                    "uf": stmt.excluded.uf,
                    "processado_em": stmt.excluded.processado_em,
                },
            )
        )
        return len(valores)

    async def _gravar_bens(
        self, sessao: AsyncSession, cnpj: str, lote: LotePersistenciaSped
    ) -> int:
        """Grava o catalogo de bens (0300) com upsert por (cnpj, cod_item)."""
        if not lote.bens_cadastro:
            return 0
        valores = [
            {
                "cnpj": cnpj,
                "cod_item": r.cod_item,
                "descr_item": r.descr_item,
                "tip_item": r.tip_item,
                "ncm": r.ncm,
                "class_item": r.class_item,
                "vl_item": r.vl_item,
            }
            for r in lote.bens_cadastro
        ]
        stmt = sqlite_insert(BemCadastroModel).values(valores)
        await sessao.execute(
            stmt.on_conflict_do_update(
                index_elements=["cnpj", "cod_item"],
                set_={
                    "descr_item": stmt.excluded.descr_item,
                    "tip_item": stmt.excluded.tip_item,
                    "ncm": stmt.excluded.ncm,
                    "class_item": stmt.excluded.class_item,
                    "vl_item": stmt.excluded.vl_item,
                },
            )
        )
        return len(valores)

    async def _gravar_componentes(
        self, sessao: AsyncSession, cnpj: str, lote: LotePersistenciaSped
    ) -> int:
        """Grava os componentes (0305) com upsert por chave natural."""
        if not lote.bens_componentes:
            return 0
        valores = [
            {
                "cnpj": cnpj,
                "cod_item": r.cod_item,
                "cod_item_comp": r.cod_item_comp,
                "qt_comp": r.qt_comp,
            }
            for r in lote.bens_componentes
        ]
        stmt = sqlite_insert(BemComponenteModel).values(valores)
        await sessao.execute(
            stmt.on_conflict_do_update(
                index_elements=["cnpj", "cod_item", "cod_item_comp"],
                set_={"qt_comp": stmt.excluded.qt_comp},
            )
        )
        return len(valores)

    async def _gravar_saldos(
        self,
        sessao: AsyncSession,
        cnpj: str,
        competencia: str,
        lote: LotePersistenciaSped,
    ) -> int:
        """Grava os saldos CIAP (G110)."""
        if not lote.ciap_saldos:
            return 0
        valores = [
            {
                "cnpj": cnpj,
                "competencia": competencia,
                "vl_bc_tot": r.vl_bc_tot,
                "vl_icms": r.vl_icms,
                "cod_pis": r.cod_pis,
                "cod_cofins": r.cod_cofins,
            }
            for r in lote.ciap_saldos
        ]
        await sessao.execute(sqlite_insert(CiapSaldoModel).values(valores))
        return len(valores)

    async def _gravar_movimentos(
        self,
        sessao: AsyncSession,
        cnpj: str,
        competencia: str,
        lote: LotePersistenciaSped,
    ) -> int:
        """Grava os movimentos de bens (G125)."""
        if not lote.bens_movimentos:
            return 0
        valores = [
            {
                "cnpj": cnpj,
                "competencia": competencia,
                "cod_ind_bem": r.cod_ind_bem,
                "dt_mov": r.dt_mov,
                "tipo_mov": r.tipo_mov.value,
                "vl_imob_icms_op": r.vl_imob_icms_op,
                "vl_imob_icms_st": r.vl_imob_icms_st,
                "vl_imob_icms_frt": r.vl_imob_icms_frt,
                "vl_imob_icms_dif": r.vl_imob_icms_dif,
                "num_parc": r.num_parc,
                "vl_parc_pass": r.vl_parc_pass,
            }
            for r in lote.bens_movimentos
        ]
        await sessao.execute(sqlite_insert(BemMovimentoModel).values(valores))
        return len(valores)

    async def _gravar_vinculos(
        self,
        sessao: AsyncSession,
        cnpj: str,
        competencia: str,
        lote: LotePersistenciaSped,
    ) -> int:
        """Grava os vinculos bem <-> NF-e (G130)."""
        if not lote.vinculos_bem_nfe:
            return 0
        valores = [
            {
                "cnpj": cnpj,
                "competencia": competencia,
                "chave_nfe": r.chave_nfe,
                "cod_item": r.cod_item,
            }
            for r in lote.vinculos_bem_nfe
        ]
        stmt = sqlite_insert(VinculoBemNfeModel).values(valores)
        await sessao.execute(
            stmt.on_conflict_do_nothing(
                index_elements=["cnpj", "competencia", "chave_nfe", "cod_item"]
            )
        )
        return len(valores)

    async def _gravar_notas(
        self,
        sessao: AsyncSession,
        cnpj: str,
        competencia: str,
        lote: LotePersistenciaSped,
    ) -> int:
        """Grava as notas fiscais (C100)."""
        if not lote.notas_entrada:
            return 0
        valores = [
            {
                "cnpj": cnpj,
                "competencia": competencia,
                "chave_nfe": _chave_efetiva(r),
                "ind_oper": r.ind_oper,
                "ind_emit": r.ind_emit,
                "cod_part": r.cod_part,
                "cod_mod": r.cod_mod,
                "cod_sit": r.cod_sit,
                "ser": r.ser,
                "num_doc": r.num_doc,
                "dt_doc": r.dt_doc,
                "dt_e_s": r.dt_e_s,
                "vl_doc": r.vl_doc,
                "ind_pgto": r.ind_pgto,
                "vl_desc": r.vl_desc,
                "vl_abat_nt": r.vl_abat_nt,
                "vl_merc": r.vl_merc,
            }
            for r in lote.notas_entrada
        ]
        stmt = sqlite_insert(NotaEntradaModel).values(valores)
        await sessao.execute(
            stmt.on_conflict_do_update(
                index_elements=["cnpj", "competencia", "chave_nfe"],
                set_={
                    "ind_oper": stmt.excluded.ind_oper,
                    "ind_emit": stmt.excluded.ind_emit,
                    "cod_part": stmt.excluded.cod_part,
                    "cod_mod": stmt.excluded.cod_mod,
                    "cod_sit": stmt.excluded.cod_sit,
                    "ser": stmt.excluded.ser,
                    "num_doc": stmt.excluded.num_doc,
                    "dt_doc": stmt.excluded.dt_doc,
                    "dt_e_s": stmt.excluded.dt_e_s,
                    "vl_doc": stmt.excluded.vl_doc,
                    "ind_pgto": stmt.excluded.ind_pgto,
                    "vl_desc": stmt.excluded.vl_desc,
                    "vl_abat_nt": stmt.excluded.vl_abat_nt,
                    "vl_merc": stmt.excluded.vl_merc,
                },
            )
        )
        return len(valores)

    async def _gravar_itens_nota(
        self,
        sessao: AsyncSession,
        cnpj: str,
        competencia: str,
        lote: LotePersistenciaSped,
    ) -> int:
        """Grava os itens de nota (C170)."""
        if not lote.notas_entrada_itens:
            return 0
        valores = [
            {
                "cnpj": cnpj,
                "competencia": competencia,
                "chave_nfe": r.chave_nfe,
                "num_item": r.num_item,
                "cod_prod": r.cod_prod,
                "ncm": r.ncm,
                "cfop": r.cfop,
                "qtd": r.qtd,
                "vl_item": r.vl_item,
                "vl_icms": r.vl_icms,
            }
            for r in lote.notas_entrada_itens
        ]
        stmt = sqlite_insert(NotaEntradaItemModel).values(valores)
        await sessao.execute(
            stmt.on_conflict_do_update(
                index_elements=["cnpj", "competencia", "chave_nfe", "num_item"],
                set_={
                    "cod_prod": stmt.excluded.cod_prod,
                    "ncm": stmt.excluded.ncm,
                    "cfop": stmt.excluded.cfop,
                    "qtd": stmt.excluded.qtd,
                    "vl_item": stmt.excluded.vl_item,
                    "vl_icms": stmt.excluded.vl_icms,
                },
            )
        )
        return len(valores)


def _chave_efetiva(registro: RegistroC100) -> str:
    """Devolve a chave de acesso da nota, ou uma chave sintetica se vazia.

    `COD_SIT=05` (numeracao inutilizada) permite C100 sem CHV_NFE. Nesses
    casos a chave primaria da tabela precisa de um valor - geramos um
    deterministico a partir de (participante, serie, numero do documento),
    de modo que o reprocessamento do mesmo arquivo gere a mesma chave
    (upsert sem duplicar).
    """
    if registro.chave_nfe:
        return registro.chave_nfe
    bruto = f"{registro.cod_part}|{registro.ser or ''}|{registro.num_doc}"
    digest = hashlib.sha256(bruto.encode("utf-8")).hexdigest()[:32]
    return f"SYNTH-{digest}"


__all__ = ["SqlAlchemyRegistrosSpedRepository"]
