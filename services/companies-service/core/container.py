"""Container de injecao de dependencias do companies-service.

A composicao acontece **na borda**: e o unico lugar que conhece as
implementacoes concretas das ports.
"""

from __future__ import annotations

from dataclasses import dataclass

from application.use_cases.atualizar_empresa import AtualizarEmpresaUseCase
from application.use_cases.cadastrar_empresa import CadastrarEmpresaUseCase
from application.use_cases.listar_empresas import ListarEmpresasUseCase
from application.use_cases.obter_empresa import ObterEmpresaUseCase
from core.config import Configuracoes
from infrastructure.adapters.relogio_e_ids import RelogioSistema, UuidGerador
from infrastructure.persistence.repositories.sqlalchemy_empresa_repository import (
    SqlAlchemyEmpresaRepository,
)
from infrastructure.persistence.session import criar_engine, criar_session_factory


@dataclass(frozen=True, slots=True)
class Container:
    """Reuniao das dependencias do servico, prontas para uso."""

    cadastrar_empresa: CadastrarEmpresaUseCase
    atualizar_empresa: AtualizarEmpresaUseCase
    obter_empresa: ObterEmpresaUseCase
    listar_empresas: ListarEmpresasUseCase


def construir_container(
    configuracoes: Configuracoes,
    *,
    session_factory: object | None = None,
) -> Container:
    """Monta o container a partir da configuracao do ambiente.

    `session_factory` permite injetar uma fabrica de sessoes pronta (usada
    pelos testes de integracao), sem acoplar o container ao engine.
    """
    fabrica = session_factory or criar_session_factory(criar_engine(configuracoes.database_url))

    repositorio = SqlAlchemyEmpresaRepository(fabrica)  # type: ignore[arg-type]
    relogio = RelogioSistema()
    gerador_id = UuidGerador()

    return Container(
        cadastrar_empresa=CadastrarEmpresaUseCase(repositorio, relogio, gerador_id),
        atualizar_empresa=AtualizarEmpresaUseCase(repositorio, relogio),
        obter_empresa=ObterEmpresaUseCase(repositorio),
        listar_empresas=ListarEmpresasUseCase(repositorio),
    )
