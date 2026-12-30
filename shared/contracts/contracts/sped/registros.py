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

    Conforme Guia Pratico EFD ICMS/IPI (leiaute 3.2.4 / NT 2026.001 v 1.0):

    * `SI` - Saldo inicial de bens imobilizados (abertura).
    * `IM` - Imobilizacao de bem individual (aquisicao de bem).
      **Efeito no calculo 1/48**: ENTRADA - gera direito a 48 parcelas de
      credito de ICMS.
    * `IA` - Imobilizacao em Andamento - Componente (bem em construcao).
      **Efeito no calculo 1/48**: ENTRADA - gera direito a 48 parcelas
      quando houver a conclusao (registro `CI`).
    * `CI` - Conclusao de Imobilizacao em Andamento - Bem Resultante.
      **Efeito no calculo 1/48**: ENTRADA - marca o inicio da contagem
      das 48 parcelas do bem resultante.
    * `MC` - Imobilizacao oriunda do Ativo Circulante (reclassificacao).
      **Efeito no calculo 1/48**: ENTRADA - trata o bem como imobilizado
      a partir desta data, gerando 48 parcelas.
    * `BA` - Baixa do bem - Fim do periodo de apropriacao.
      **Efeito no calculo 1/48**: SAIDA - estorno proporcional do
      saldo remanescente conforme indice de participacao.
    * `AT` - Alienacao ou Transferencia.
      **Efeito no calculo 1/48**: SAIDA - estorno proporcional do saldo
      remanescente (mesma regra da BA).
    * `PE` - Perecimento, Extravio ou Deterioracao.
      **Efeito no calculo 1/48**: SAIDA - estorno total do saldo
      remanescente (caso fortuito sem geracao de receita).
    * `OT` - Outras Saidas do Imobilizado.
      **Efeito no calculo 1/48**: SAIDA - estorno proporcional.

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
    OT = "OT"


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
    """Movimentacao do bem ou componente do Ativo Imobilizado (Bloco G).

    Layout oficial EFD ICMS/IPI (Guia Pratico 3.2.4 / NT 2026.001 v 1.0):
    |01|REG|02|COD_IND_BEM|03|DT_MOV|04|TIPO_MOV|
    |05|VL_IMOB_ICMS_OP|06|VL_IMOB_ICMS_ST|07|VL_IMOB_ICMS_FRT|
    |08|VL_IMOB_ICMS_DIF|09|NUM_PARC|10|VL_PARC_PASS|

    O sped-service persiste todos os 4 valores de ICMS (operacao propria,
    ST, frete, diferencial) para que o credit-service realize a apuracao
    1/48 e o estorno proporcional. O campo `vl_imob_icms_op` (campo 05)
    e a base para a geracao de credito; os demais (ST, frete, dif. aliquota)
    sao registrados para conferencia e cruzamento.
    """

    model_config = ConfigDict(frozen=True)

    cod_ind_bem: str = Field(
        min_length=1, max_length=60,
        description="Codigo individualizado do bem (COD_IND_BEM, controle patrimonial)",
    )
    dt_mov: date = Field(description="Data da movimentacao ou do saldo inicial (AAAAMMDD)")
    tipo_mov: MovimentoCIAP = Field(description="Tipo da movimentacao (SI/IM/IA/CI/MC/BA/AT/PE/OT)")
    vl_imob_icms_op: Decimal = Field(default=Decimal("0"), description="ICMS da Operacao Propria")
    vl_imob_icms_st: Decimal = Field(default=Decimal("0"), description="ICMS da ST na entrada")
    vl_imob_icms_frt: Decimal = Field(default=Decimal("0"), description="ICMS sobre frete")
    vl_imob_icms_dif: Decimal = Field(default=Decimal("0"), description="ICMS - Diferencial de aliquota")
    num_parc: int | None = Field(default=None, ge=1, le=999, description="Numero da parcela do ICMS (1..999)")
    vl_parc_pass: Decimal = Field(
        default=Decimal("0"),
        description="Valor da parcela passivel de apropriacao (antes da participacao percentual)",
    )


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
    """Nota fiscal (Bloco C).

    Layout oficial EFD ICMS/IPI (Guia Pratico 3.2.4):
    |01|REG|02|IND_OPER|03|IND_EMIT|04|COD_PART|05|COD_MOD|06|COD_SIT|
    |07|SER|08|NUM_DOC|09|CHV_NFE|10|DT_DOC|11|DT_E_S|12|VL_DOC|
    |13|IND_PGTO|14|VL_DESC|15|VL_ABAT_NT|16|VL_MERC|

    O parser usa `vl_doc` (campo 12, valor total do documento fiscal)
    conforme o Guia Pratico - eh o valor oficial a ser considerado
    para o credito de ICMS sobre imobilizado.
    """

    model_config = ConfigDict(frozen=True)

    ind_oper: str = Field(min_length=1, max_length=1, description="0=Entrada, 1=Saida")
    ind_emit: str = Field(min_length=1, max_length=1, description="0=Emissao propria, 1=Terceiros")
    cod_part: str = Field(min_length=1, max_length=60, description="Codigo do participante (reg 0150)")
    cod_mod: str = Field(min_length=2, max_length=2, description="Modelo do documento fiscal")
    cod_sit: str = Field(min_length=2, max_length=2, description="Codigo da situacao do documento")
    ser: str | None = Field(default=None, max_length=3, description="Serie do documento fiscal")
    num_doc: str = Field(min_length=1, max_length=9, description="Numero do documento fiscal")
    chave_nfe: str = Field(
        default="", min_length=0, max_length=44,
        description="Chave de NF-e (44 digitos; obrigatoria exceto COD_SIT=05)",
    )
    dt_doc: date = Field(description="Data de emissao do documento fiscal (AAAAMMDD)")
    dt_e_s: date | None = Field(
        default=None, description="Data de entrada ou saida (AAAAMMDD)",
    )
    vl_doc: Decimal = Field(description="Valor total do documento fiscal (campo 12 oficial)")
    ind_pgto: str = Field(min_length=1, max_length=1, description="0=A vista, 1=A prazo, 2=Outros")
    vl_desc: Decimal = Field(default=Decimal("0"), description="Valor total do desconto")
    vl_abat_nt: Decimal = Field(default=Decimal("0"), description="Abatimento nao tributado")
    vl_merc: Decimal = Field(default=Decimal("0"), description="Valor das mercadorias")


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
