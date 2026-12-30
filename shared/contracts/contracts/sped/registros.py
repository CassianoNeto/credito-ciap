"""Contratos dos registros do SPED Fiscal EFD ICMS/IPI usados pelo sped-service.

Cada registro e um modelo Pydantic com validacao de formato (sem DV de chave
NFe, sem regra fiscal). Validacoes de dominio (DV modulo 11, regras de
movimentacao CIAP, semantica de cada campo) vivem no dominio do sped-service.

Os campos monetarios sao `Decimal` para preservar precisao; o parser converte
o texto do SPED em `Decimal` no momento da materializacao. Campos opcionais
que podem faltar no arquivo permanecem como `... | None = None`.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class MovimentoCIAP(StrEnum):
    """Codigos de movimentacao do bem no Bloco G (registro G125).

    Conforme Guia Pratico EFD ICMS/IPI:
    * `SI` - Saldo inicial
    * `IM` - Imobilizacao (aquisicao de bem)
    * `IA` - Incremento de valor / ajuste
    * `CI` - Correcao de informacao
    * `MC` - Mudanca de categoria / classificacao
    * `BA` - Baixa
    * `AT` - Ativacao
    * `PE` - Transferencia / penhoridade

    A regra "rejeitar codigo desconhecido" e do **parser** (dominio do
    sped-service), nao deste contrato: novos codigos podem ser adicionados
    em versao futura do layout EFD ICMS/IPI.
    """

    SI = "SI"
    IM = "IM"
    IA = "IA"
    CI = "CI"
    MC = "MC"
    BA = "BA"
    AT = "AT"
    PE = "PE"


class Registro0000(BaseModel):
    """Registro de abertura do arquivo SPED Fiscal: identifica a empresa e o periodo."""

    model_config = ConfigDict(frozen=True)

    cnpj: str = Field(min_length=14, max_length=14, description="CNPJ do declarante (14 digitos)")
    ie: str = Field(description="Inscricao Estadual")
    dt_ini: date = Field(description="Data inicial do periodo")
    dt_fim: date = Field(description="Data final do periodo")
    cod_fin: str = Field(description="Codigo da finalidade do arquivo")
    uf: str = Field(min_length=2, max_length=2, description="Sigla da UF")


class Registro0300(BaseModel):
    """Cadastro de bens ou componentes do ativo imobilizado (Bloco 0)."""

    model_config = ConfigDict(frozen=True)

    cod_item: str = Field(min_length=1, max_length=60)
    descr_item: str = Field(min_length=1, max_length=255)
    tip_item: str = Field(min_length=1, max_length=2)
    ncm: str | None = Field(default=None, min_length=8, max_length=8)
    class_item: str | None = None
    vl_item: Decimal = Field(description="Valor do item")


class Registro0305(BaseModel):
    """Componentes de um bem do imobilizado (Bloco 0)."""

    model_config = ConfigDict(frozen=True)

    cod_item_comp: str = Field(min_length=1, max_length=60)
    qt_comp: Decimal = Field(description="Quantidade do componente")


class RegistroG110(BaseModel):
    """Saldo CIAP do periodo + coeficientes de creditamento."""

    model_config = ConfigDict(frozen=True)

    vl_bc_tot: Decimal = Field(description="Valor da base de calculo total")
    vl_icms: Decimal = Field(description="Valor do ICMS")
    cod_pis: str = Field(description="Codigo de creditamento do PIS")
    cod_cofins: str = Field(description="Codigo de creditamento da COFINS")


class RegistroG125(BaseModel):
    """Movimentacao do bem no periodo (Bloco G)."""

    model_config = ConfigDict(frozen=True)

    cod_item: str = Field(min_length=1, max_length=60)
    movimento: MovimentoCIAP
    dt_mov: date
    vl_item: Decimal
    cod_pis: str | None = None
    cod_cofins: str | None = None


class RegistroG130(BaseModel):
    """Vinculo bem -> documento fiscal (Bloco G)."""

    model_config = ConfigDict(frozen=True)

    chave_nfe: str = Field(
        min_length=44, max_length=44,
        description="Chave de acesso da NF-e (44 digitos; DV validado no dominio)",
    )
    cod_item: str = Field(min_length=1, max_length=60)


class RegistroG140(BaseModel):
    """Item do documento fiscal relacionado ao bem (Bloco G)."""

    model_config = ConfigDict(frozen=True)

    chave_nfe: str = Field(min_length=44, max_length=44)
    num_item: int = Field(ge=1)
    cod_prod: str = Field(min_length=1, max_length=60)
    vl_item: Decimal


class RegistroC100(BaseModel):
    """Nota fiscal de entrada (Bloco C)."""

    model_config = ConfigDict(frozen=True)

    chave_nfe: str = Field(min_length=44, max_length=44)
    cod_mod: str = Field(min_length=2, max_length=2, description="Modelo do documento fiscal")
    cod_sit: str = Field(min_length=2, max_length=2, description="Codigo da situacao do documento")
    vl_tot: Decimal = Field(description="Valor total da nota")
    vl_icms: Decimal = Field(description="Valor do ICMS")


class RegistroC170(BaseModel):
    """Item da nota fiscal de entrada (Bloco C)."""

    model_config = ConfigDict(frozen=True)

    num_item: int = Field(ge=1)
    cod_prod: str = Field(min_length=1, max_length=60)
    ncm: str = Field(min_length=8, max_length=8)
    cfop: str = Field(min_length=4, max_length=4)
    qtd: Decimal
    vl_item: Decimal
    vl_icms: Decimal
