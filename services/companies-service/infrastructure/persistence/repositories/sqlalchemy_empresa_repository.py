"""Implementacao do port `RepositorioEmpresa` sobre SQLAlchemy.

Implementa o port por *duck typing* (Python e estrutural): **nao** herda de
`typing.Protocol`. Ver `docs/adr/ADR-001-ports-sem-heranca-de-protocol.md`.
"""

from __future__ import annotations

import logging

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from domain.entities.empresa import Empresa
from domain.entities.regime_vigencia import RegimeTributario
from domain.exceptions.empresa import EmpresaJaCadastrada
from domain.value_objects.cnpj import CNPJ
from infrastructure.persistence.models.empresa_model import EmpresaModel

logger = logging.getLogger(__name__)


class SqlAlchemyEmpresaRepository:
    """Repository de empresas persistido em SQLite (ou Postgres, no caminho de migracao).

    Satisfaz o port `RepositorioEmpresa` estruturalmente.

    O escopo de CNPJ e aplicado **no SQL** (clausula `IN`), e nao como filtro
    posterior em Python.
    """

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def obter_por_cnpj(self, cnpj: CNPJ) -> Empresa | None:
        """Busca a empresa pelo CNPJ."""
        async with self._session_factory() as sessao:
            statement = select(EmpresaModel).where(EmpresaModel.cnpj == str(cnpj))
            modelo = (await sessao.execute(statement)).scalar_one_or_none()
            return self._para_entidade(modelo) if modelo else None

    async def obter_por_id(self, empresa_id: str) -> Empresa | None:
        """Busca a empresa pelo identificador."""
        async with self._session_factory() as sessao:
            statement = select(EmpresaModel).where(EmpresaModel.id == empresa_id)
            modelo = (await sessao.execute(statement)).scalar_one_or_none()
            return self._para_entidade(modelo) if modelo else None

    async def salvar(self, empresa: Empresa) -> None:
        """Insere ou atualiza a empresa conforme a chave natural (CNPJ)."""
        async with self._session_factory() as sessao:
            try:
                statement = select(EmpresaModel).where(EmpresaModel.cnpj == str(empresa.cnpj))
                modelo = (await sessao.execute(statement)).scalar_one_or_none()

                if modelo is None:
                    sessao.add(self._para_modelo(empresa))
                else:
                    self._aplicar_modelo(empresa, modelo)

                await sessao.commit()
            except IntegrityError as exc:
                await sessao.rollback()
                logger.exception(
                    "falha de integridade ao salvar empresa",
                    extra={"cnpj": str(empresa.cnpj), "empresa_id": empresa.id},
                )
                raise EmpresaJaCadastrada(str(empresa.cnpj)) from exc

    async def listar(
        self,
        *,
        uf: str | None = None,
        regime_tributario: str | None = None,
        situacao: str | None = None,
        busca: str | None = None,
        escopo_cnpjs: tuple[str, ...] | None = None,
        pagina: int = 1,
        tamanho: int = 50,
    ) -> tuple[list[Empresa], int]:
        """Lista as empresas com filtros, escopo e paginacao."""
        async with self._session_factory() as sessao:
            filtros = []
            if uf:
                filtros.append(EmpresaModel.uf == uf)
            if regime_tributario:
                filtros.append(EmpresaModel.regime_tributario == regime_tributario)
            if situacao:
                filtros.append(EmpresaModel.situacao == situacao)
            if busca:
                termo = f"%{busca}%"
                filtros.append(
                    or_(
                        EmpresaModel.razao_social.ilike(termo),
                        EmpresaModel.nome_fantasia.ilike(termo),
                        EmpresaModel.cnpj.ilike(termo),
                    )
                )
            if escopo_cnpjs is not None:
                if not escopo_cnpjs:
                    return [], 0
                filtros.append(EmpresaModel.cnpj.in_(escopo_cnpjs))

            total = (
                await sessao.execute(select(func.count()).select_from(EmpresaModel).where(*filtros))
            ).scalar_one()

            statement = (
                select(EmpresaModel)
                .where(*filtros)
                .order_by(EmpresaModel.razao_social)
                .offset((pagina - 1) * tamanho)
                .limit(tamanho)
            )
            modelos = (await sessao.execute(statement)).scalars().all()
            return [self._para_entidade(modelo) for modelo in modelos], int(total)

    @staticmethod
    def _para_modelo(empresa: Empresa) -> EmpresaModel:
        """Converte a entidade de dominio no modelo ORM."""
        return EmpresaModel(
            id=empresa.id,
            cnpj=str(empresa.cnpj),
            razao_social=empresa.razao_social,
            nome_fantasia=empresa.nome_fantasia,
            inscricao_estadual=empresa.inscricao_estadual,
            uf=empresa.uf,
            municipio=empresa.municipio,
            regime_tributario=empresa.regime_tributario.value,
            situacao=empresa.situacao,
            contador_responsavel=empresa.contador_responsavel,
            data_abertura=empresa.data_abertura,
            criada_em=empresa.criada_em,
            atualizada_em=empresa.atualizada_em,
        )

    @staticmethod
    def _aplicar_modelo(empresa: Empresa, modelo: EmpresaModel) -> None:
        """Atualiza o modelo ORM existente com o estado da entidade."""
        modelo.razao_social = empresa.razao_social
        modelo.nome_fantasia = empresa.nome_fantasia
        modelo.inscricao_estadual = empresa.inscricao_estadual
        modelo.uf = empresa.uf
        modelo.municipio = empresa.municipio
        modelo.regime_tributario = empresa.regime_tributario.value
        modelo.situacao = empresa.situacao
        modelo.contador_responsavel = empresa.contador_responsavel
        modelo.data_abertura = empresa.data_abertura
        modelo.atualizada_em = empresa.atualizada_em

    @staticmethod
    def _para_entidade(modelo: EmpresaModel) -> Empresa:
        """Converte o modelo ORM na entidade de dominio."""
        return Empresa(
            id=modelo.id,
            cnpj=CNPJ(modelo.cnpj),
            razao_social=modelo.razao_social,
            nome_fantasia=modelo.nome_fantasia,
            inscricao_estadual=modelo.inscricao_estadual,
            uf=modelo.uf,
            municipio=modelo.municipio,
            regime_tributario=RegimeTributario(modelo.regime_tributario),
            situacao=modelo.situacao,
            contador_responsavel=modelo.contador_responsavel,
            data_abertura=modelo.data_abertura,
            criada_em=modelo.criada_em,
            atualizada_em=modelo.atualizada_em,
        )
