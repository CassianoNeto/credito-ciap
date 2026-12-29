"""Container de dependencias do auth-service (composicao na borda)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from application.use_cases.emitir_token import (
    EmitirTokenUseCase,
    RegistrarUsuarioUseCase,
    RevogarTokenUseCase,
)
from core.config import Configuracoes
from infrastructure.persistence.repositories.sqlalchemy_usuario_repository import (
    SqlAlchemyUsuarioRepository,
)
from infrastructure.persistence.session import criar_engine, criar_session_factory
from infrastructure.security.argon2_verificador import Argon2VerificadorSenha
from infrastructure.security.jwt_emissor import JwtEmissor


@dataclass(slots=True)
class Container:
    """Dependencias do auth-service."""

    engine: AsyncEngine
    session_factory: async_sessionmaker[AsyncSession]
    repositorio_usuario: SqlAlchemyUsuarioRepository
    verificador_senha: Argon2VerificadorSenha
    emissor_token: JwtEmissor
    emitir_token: EmitirTokenUseCase
    revogar_token: RevogarTokenUseCase
    registrar_usuario: RegistrarUsuarioUseCase

    async def encerrar(self) -> None:
        """Libera o pool de conexoes."""
        await self.engine.dispose()


def construir_container(
    config: Configuracoes,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> Container:
    """Monta o container com as implementacoes concretas."""
    engine = criar_engine(config.database_url)
    fabrica = session_factory or criar_session_factory(engine)
    repositorio = SqlAlchemyUsuarioRepository(fabrica)
    verificador = Argon2VerificadorSenha()
    emissor = JwtEmissor(
        chave=config.jwt_chave,
        algoritmo=config.jwt_algoritmo,
        emissor=config.jwt_emissor,
        audiencia=config.jwt_audiencia,
        expiracao_minutos=config.jwt_expiracao_minutos,
    )

    return Container(
        engine=engine,
        session_factory=fabrica,
        repositorio_usuario=repositorio,
        verificador_senha=verificador,
        emissor_token=emissor,
        emitir_token=EmitirTokenUseCase(repositorio, verificador, emissor),
        revogar_token=RevogarTokenUseCase(emissor),
        registrar_usuario=RegistrarUsuarioUseCase(repositorio, verificador),
    )
