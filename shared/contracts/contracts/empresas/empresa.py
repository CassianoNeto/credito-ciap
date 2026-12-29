"""Contratos do companies-service: cadastro das empresas da carteira."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from contracts.common.tipos import CnpjTexto, RegimeTributario, Uf


class SituacaoEmpresa(str):
    """Situacao cadastral da empresa no portfolio."""

    ATIVA = "ATIVA"
    INATIVA = "INATIVA"
    SUSPENSA = "SUSPENSA"


class CriarEmpresaRequest(BaseModel):
    """Dados de entrada para cadastrar uma empresa."""

    model_config = ConfigDict(str_strip_whitespace=True)

    cnpj: CnpjTexto
    razao_social: str = Field(min_length=2, max_length=200)
    nome_fantasia: str | None = Field(default=None, max_length=200)
    inscricao_estadual: str | None = Field(default=None, max_length=20)
    uf: Uf
    municipio: str = Field(min_length=2, max_length=120)
    regime_tributario: RegimeTributario
    situacao: str = Field(default=SituacaoEmpresa.ATIVA)
    contador_responsavel: str | None = Field(default=None, max_length=150)
    data_abertura: date | None = None

    @field_validator("razao_social", "municipio")
    @classmethod
    def _nao_vazio(cls, valor: str) -> str:
        if not valor.strip():
            raise ValueError("campo nao pode ser composed apenas por espacos")
        return valor.strip()


class AtualizarEmpresaRequest(BaseModel):
    """Dados de entrada para atualizar uma empresa. Ausente = nao alterar."""

    model_config = ConfigDict(str_strip_whitespace=True)

    razao_social: str | None = Field(default=None, min_length=2, max_length=200)
    nome_fantasia: str | None = Field(default=None, max_length=200)
    inscricao_estadual: str | None = Field(default=None, max_length=20)
    uf: Uf | None = None
    municipio: str | None = Field(default=None, min_length=2, max_length=120)
    regime_tributario: RegimeTributario | None = None
    situacao: str | None = None
    contador_responsavel: str | None = Field(default=None, max_length=150)
    data_abertura: date | None = None


class EmpresaResponse(BaseModel):
    """Dados de saida de uma empresa."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    cnpj: str
    razao_social: str
    nome_fantasia: str | None = None
    inscricao_estadual: str | None = None
    uf: Uf
    municipio: str
    regime_tributario: RegimeTributario
    situacao: str
    contador_responsavel: str | None = None
    data_abertura: date | None = None
    criada_em: date
    atualizada_em: date


class EmpresaSummary(BaseModel):
    """Versao resumida para listas e drill-downs."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    id: str
    cnpj: str
    razao_social: str
    uf: Uf
    regime_tributario: RegimeTributario
    situacao: str


class RegimeVigenciaResponse(BaseModel):
    """Regime tributario com vigencia - pode mudar no ano-calendario."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    regime: RegimeTributario
    vigente_de: date
    vigente_ate: date | None = None
    fundamento_legal: str | None = None


class ParametroCreditarioResponse(BaseModel):
    """Percentual de credito aplicavel, com vigencia e fundamento legal."""

    model_config = ConfigDict(frozen=True, from_attributes=True)

    uf: Uf
    ncm: str
    regime: RegimeTributario
    percentual: Decimal = Field(ge=Decimal("0"), le=Decimal("1"))
    vigente_de: date
    vigente_ate: date | None = None
    fundamento_legal: str
