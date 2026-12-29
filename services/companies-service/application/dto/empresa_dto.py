"""DTOs de entrada e saida dos casos de uso do companies-service.

Dataclasses puras: sem Pydantic e sem dependencias de framework, para que a
camada de aplicacao permaneça independente da camada web.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from domain.entities.empresa import Empresa
from domain.entities.regime_vigencia import RegimeTributario
from domain.value_objects.cnpj import CNPJ


@dataclass(frozen=True, slots=True)
class CadastrarEmpresaComando:
    """Entrada do caso de uso de cadastro de empresa."""

    cnpj: CNPJ
    razao_social: str
    uf: str
    municipio: str
    regime_tributario: RegimeTributario
    nome_fantasia: str | None = None
    inscricao_estadual: str | None = None
    situacao: str = "ATIVA"
    contador_responsavel: str | None = None
    data_abertura: date | None = None


@dataclass(frozen=True, slots=True)
class AtualizarEmpresaComando:
    """Entrada do caso de uso de atualizacao de empresa.

    Campos ausentes permanecem inalterados.
    """

    cnpj: CNPJ
    razao_social: str | None = None
    nome_fantasia: str | None = None
    inscricao_estadual: str | None = None
    uf: str | None = None
    municipio: str | None = None
    regime_tributario: RegimeTributario | None = None
    situacao: str | None = None
    contador_responsavel: str | None = None
    data_abertura: date | None = None


@dataclass(frozen=True, slots=True)
class ListarEmpresasConsulta:
    """Entrada do caso de uso de listagem de empresas."""

    uf: str | None = None
    regime_tributario: str | None = None
    situacao: str | None = None
    busca: str | None = None
    escopo_cnpjs: tuple[str, ...] | None = None
    pagina: int = 1
    tamanho: int = 50


@dataclass(frozen=True, slots=True)
class EmpresaResultado:
    """Saida dos casos de uso que operam sobre uma unica empresa."""

    id: str
    cnpj: str
    razao_social: str
    nome_fantasia: str | None
    inscricao_estadual: str | None
    uf: str
    municipio: str
    regime_tributario: RegimeTributario
    situacao: str
    contador_responsavel: str | None
    data_abertura: date | None
    criada_em: date
    atualizada_em: date

    @classmethod
    def de_entidade(cls, empresa: Empresa) -> EmpresaResultado:
        """Converte a entidade de dominio no DTO de saida."""
        return cls(
            id=empresa.id,
            cnpj=str(empresa.cnpj),
            razao_social=empresa.razao_social,
            nome_fantasia=empresa.nome_fantasia,
            inscricao_estadual=empresa.inscricao_estadual,
            uf=empresa.uf,
            municipio=empresa.municipio,
            regime_tributario=empresa.regime_tributario,
            situacao=empresa.situacao,
            contador_responsavel=empresa.contador_responsavel,
            data_abertura=empresa.data_abertura,
            criada_em=empresa.criada_em,
            atualizada_em=empresa.atualizada_em,
        )


@dataclass(frozen=True, slots=True)
class ListarEmpresasResultado:
    """Saida do caso de uso de listagem de empresas."""

    empresas: tuple[EmpresaResultado, ...]
    total: int
    pagina: int
    tamanho: int
