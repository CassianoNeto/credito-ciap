"""Repositorio de usuarios (SQLAlchemy async).

Traduz entre a entidade de dominio e o modelo ORM. A carteira de CNPJs e
guardada como CSV; `None` significa "carteira inteira".
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from domain.entities.usuario import Usuario
from infrastructure.persistence.models.usuario_model import UsuarioModel

SEPARADOR_PAPEIS = ","
SEPARADOR_CNPJ = ","


class SqlAlchemyUsuarioRepository:
    """Satisfaz a port `RepositorioUsuario` estruturalmente."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def obter_por_usuario(self, usuario: str) -> Usuario | None:
        """Busca o usuario pelo nome de login."""
        async with self._session_factory() as sessao:
            resultado = await sessao.execute(
                select(UsuarioModel).where(UsuarioModel.usuario == usuario)
            )
            modelo = resultado.scalar_one_or_none()
            return self._para_entidade(modelo) if modelo else None

    async def obter_por_id(self, usuario_id: str) -> Usuario | None:
        """Busca o usuario pelo identificador."""
        async with self._session_factory() as sessao:
            resultado = await sessao.execute(
                select(UsuarioModel).where(UsuarioModel.id == usuario_id)
            )
            modelo = resultado.scalar_one_or_none()
            return self._para_entidade(modelo) if modelo else None

    async def salvar(self, usuario: Usuario) -> None:
        """Grava o usuario (upsert por nome de login)."""
        async with self._session_factory() as sessao:
            resultado = await sessao.execute(
                select(UsuarioModel).where(UsuarioModel.usuario == usuario.usuario)
            )
            modelo = resultado.scalar_one_or_none()
            if modelo is None:
                modelo = UsuarioModel(id=usuario.id)
                sessao.add(modelo)

            modelo.usuario = usuario.usuario
            modelo.nome = usuario.nome
            modelo.hash_senha = usuario.hash_senha
            modelo.papeis = SEPARADOR_PAPEIS.join(sorted(usuario.papeis_efetivos))
            modelo.carteira_cnpjs = (
                SEPARADOR_CNPJ.join(usuario.carteira_cnpjs)
                if usuario.carteira_cnpjs is not None
                else None
            )
            modelo.ativo = usuario.ativo

            await sessao.commit()

    def _para_entidade(self, modelo: UsuarioModel) -> Usuario:
        """Converte o modelo ORM na entidade de dominio."""
        papeis = frozenset(
            papel.strip() for papel in modelo.papeis.split(SEPARADOR_PAPEIS) if papel.strip()
        )
        carteira = (
            tuple(
                cnpj.strip() for cnpj in modelo.carteira_cnpjs.split(SEPARADOR_CNPJ) if cnpj.strip()
            )
            if modelo.carteira_cnpjs
            else None
        )
        return Usuario(
            id=modelo.id,
            usuario=modelo.usuario,
            nome=modelo.nome,
            hash_senha=modelo.hash_senha,
            papeis=papeis,
            carteira_cnpjs=carteira,
            ativo=modelo.ativo,
        )
