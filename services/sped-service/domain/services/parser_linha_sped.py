"""Parser de uma linha do SPED Fiscal EFD ICMS/IPI.

Converte uma linha `|XXXX|campo1|campo2|...|` em uma tupla `(tipo, campos)`
ou em uma das entidades Pydantic (`Registro0000`, `Registro0300`, etc).

Regras nao-negociaveis:
* Tipo desconhecido -> `SpedRegistroDesconhecido` (aborta o arquivo).
* Linha com formato invalido (pipes faltando) -> `SpedFormatoInvalido`.
* Campo numerico em formato errado -> `SpedFormatoInvalido`.

Chave NFe com DV invalido -> **nao-abortivo** (retorna `None` para a chave,
o caso de uso registra o erro).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import TypeVar

from contracts.sped.registros import (
    MovimentoCIAP,
    Registro0000,
    Registro0300,
    Registro0305,
    RegistroC100,
    RegistroC170,
    RegistroG110,
    RegistroG125,
    RegistroG130,
    RegistroG140,
)

from domain.exceptions.sped import SpedFormatoInvalido, SpedRegistroDesconhecido

T = TypeVar("T")


def _dividir_linha(linha: bytes) -> list[str]:
    """Divide a linha por `|` e decodifica como ASCII. Levanta SpedFormatoInvalido."""
    try:
        partes = linha.decode("ascii").split("|")
    except UnicodeDecodeError as exc:
        raise SpedFormatoInvalido(
            "Linha com encoding nao-ASCII", trecho=linha[:200].decode("ascii", errors="replace")
        ) from exc
    if len(partes) < 3:
        raise SpedFormatoInvalido(
            f"Linha com formato invalido (poucos pipes: {len(partes)})",
            trecho=linha[:200].decode("ascii", errors="replace"),
        )
    return partes


def _decimal(texto: str, *, campo: str, linha: bytes) -> Decimal:
    """Converte texto em `Decimal`. Levanta SpedFormatoInvalido em erro de parsing."""
    if not texto:
        return Decimal("0")
    try:
        return Decimal(texto)
    except InvalidOperation as exc:
        raise SpedFormatoInvalido(
            f"campo '{campo}' nao e numero decimal: {texto!r}",
            trecho=linha[:200].decode("ascii", errors="replace"),
        ) from exc


def _inteiro(texto: str, *, campo: str, linha: bytes) -> int:
    """Converte texto em `int`. Levanta SpedFormatoInvalido em erro de parsing."""
    if not texto:
        return 0
    try:
        return int(texto)
    except ValueError as exc:
        raise SpedFormatoInvalido(
            f"campo '{campo}' nao e inteiro: {texto!r}",
            trecho=linha[:200].decode("ascii", errors="replace"),
        ) from exc


def _data(texto: str, *, campo: str, linha: bytes) -> date:
    """Converte texto no formato `AAAAMMDD` em `date`."""
    if len(texto) != 8:
        raise SpedFormatoInvalido(
            f"campo '{campo}' nao e data AAAAMMDD: {texto!r}",
            trecho=linha[:200].decode("ascii", errors="replace"),
        )
    try:
        return datetime.strptime(texto, "%Y%m%d").date()
    except ValueError as exc:
        raise SpedFormatoInvalido(
            f"campo '{campo}' com data invalida: {texto!r}",
            trecho=linha[:200].decode("ascii", errors="replace"),
        ) from exc


def _opcional_data(texto: str, *, campo: str, linha: bytes) -> date | None:
    """Como `_data`, mas devolve `None` se o campo estiver vazio."""
    if not texto:
        return None
    return _data(texto, campo=campo, linha=linha)


def _opcional_inteiro(texto: str, *, campo: str, linha: bytes) -> int | None:
    """Como `_inteiro`, mas devolve `None` se o campo estiver vazio."""
    if not texto:
        return None
    return _inteiro(texto, campo=campo, linha=linha)


def _campo(partes: list[str], indice: int) -> str:
    """Devolve o campo na posicao `indice` ou string vazia se faltar."""
    if indice >= len(partes):
        return ""
    return partes[indice].strip()


def tipo_registro(linha: bytes) -> str:
    """Devolve o tipo de registro (posicao 2 da linha entre pipes).

    Levanta `SpedFormatoInvalido` se a linha nao tiver o tipo nos primeiros
    5 caracteres (`|XXXX|`).
    """
    partes = _dividir_linha(linha)
    if len(partes) < 2 or len(partes[1]) != 4:
        raise SpedFormatoInvalido(
            "Linha sem tipo de registro nos 5 primeiros caracteres",
            trecho=linha[:200].decode("ascii", errors="replace"),
        )
    return partes[1]


def parsear_linha(linha: bytes) -> object:
    """Parseia uma linha SPED no registro correspondente (entidade Pydantic).

    O retorno e tipado como `object` porque o tipo concreto depende do
    registro (Registro0000, Registro0300, etc). O caller (caso de uso)
    despacha por `isinstance` ou por tipo do registro.

    Levanta:
    * `SpedRegistroDesconhecido` se o tipo nao estiver mapeado.
    * `SpedFormatoInvalido` se a linha estiver malformada ou campo invalido.
    """
    partes = _dividir_linha(linha)
    tipo = partes[1]

    if tipo == "0000":
        return Registro0000(
            cnpj=_campo(partes, 2),
            ie=_campo(partes, 3),
            dt_ini=_data(_campo(partes, 4), campo="DT_INI", linha=linha),
            dt_fim=_data(_campo(partes, 5), campo="DT_FIM", linha=linha),
            cod_fin=_campo(partes, 6),
            uf=_campo(partes, 7),
        )
    if tipo == "0300":
        return Registro0300(
            cod_item=_campo(partes, 2),
            descr_item=_campo(partes, 3),
            tip_item=_campo(partes, 4),
            ncm=_campo(partes, 5) or None,
            class_item=_campo(partes, 6) or None,
            vl_item=_decimal(_campo(partes, 7), campo="VL_ITEM", linha=linha),
        )
    if tipo == "0305":
        return Registro0305(
            cod_item_comp=_campo(partes, 2),
            qt_comp=_decimal(_campo(partes, 3), campo="QT_COMP", linha=linha),
        )
    if tipo == "G110":
        return RegistroG110(
            vl_bc_tot=_decimal(_campo(partes, 2), campo="VL_BC_TOT", linha=linha),
            vl_icms=_decimal(_campo(partes, 3), campo="VL_ICMS", linha=linha),
            cod_pis=_campo(partes, 4),
            cod_cofins=_campo(partes, 5),
        )
    if tipo == "G125":
        tipo_mov = MovimentoCIAP(_campo(partes, 4))
        return RegistroG125(
            cod_ind_bem=_campo(partes, 2),
            dt_mov=_data(_campo(partes, 3), campo="DT_MOV", linha=linha),
            tipo_mov=tipo_mov,
            vl_imob_icms_op=_decimal(_campo(partes, 5), campo="VL_IMOB_ICMS_OP", linha=linha),
            vl_imob_icms_st=_decimal(_campo(partes, 6), campo="VL_IMOB_ICMS_ST", linha=linha),
            vl_imob_icms_frt=_decimal(_campo(partes, 7), campo="VL_IMOB_ICMS_FRT", linha=linha),
            vl_imob_icms_dif=_decimal(_campo(partes, 8), campo="VL_IMOB_ICMS_DIF", linha=linha),
            num_parc=_opcional_inteiro(_campo(partes, 9), campo="NUM_PARC", linha=linha),
            vl_parc_pass=_decimal(_campo(partes, 10), campo="VL_PARC_PASS", linha=linha),
        )
    if tipo == "G130":
        return RegistroG130(
            chave_nfe=_campo(partes, 2),
            cod_item=_campo(partes, 3),
        )
    if tipo == "G140":
        return RegistroG140(
            chave_nfe=_campo(partes, 2),
            num_item=_inteiro(_campo(partes, 3), campo="NUM_ITEM", linha=linha),
            cod_prod=_campo(partes, 4),
            vl_item=_decimal(_campo(partes, 5), campo="VL_ITEM", linha=linha),
        )
    if tipo == "C100":
        # Layout oficial:
        # 01=REG 02=IND_OPER 03=IND_EMIT 04=COD_PART 05=COD_MOD 06=COD_SIT
        # 07=SER 08=NUM_DOC 09=CHV_NFE 10=DT_DOC 11=DT_E_S 12=VL_DOC
        # 13=IND_PGTO 14=VL_DESC 15=VL_ABAT_NT 16=VL_MERC
        return RegistroC100(
            ind_oper=_campo(partes, 2),
            ind_emit=_campo(partes, 3),
            cod_part=_campo(partes, 4),
            cod_mod=_campo(partes, 5),
            cod_sit=_campo(partes, 6),
            ser=_campo(partes, 7) or None,
            num_doc=_campo(partes, 8),
            chave_nfe=_campo(partes, 9),
            dt_doc=_data(_campo(partes, 10), campo="DT_DOC", linha=linha),
            dt_e_s=_opcional_data(_campo(partes, 11), campo="DT_E_S", linha=linha),
            vl_doc=_decimal(_campo(partes, 12), campo="VL_DOC", linha=linha),
            ind_pgto=_campo(partes, 13),
            vl_desc=_decimal(_campo(partes, 14), campo="VL_DESC", linha=linha),
            vl_abat_nt=_decimal(_campo(partes, 15), campo="VL_ABAT_NT", linha=linha),
            vl_merc=_decimal(_campo(partes, 16), campo="VL_MERC", linha=linha),
        )
    if tipo == "C170":
        return RegistroC170(
            num_item=_inteiro(_campo(partes, 2), campo="NUM_ITEM", linha=linha),
            cod_prod=_campo(partes, 3),
            ncm=_campo(partes, 4),
            cfop=_campo(partes, 5),
            qtd=_decimal(_campo(partes, 6), campo="QTD", linha=linha),
            vl_item=_decimal(_campo(partes, 7), campo="VL_ITEM", linha=linha),
            vl_icms=_decimal(_campo(partes, 8), campo="VL_ICMS", linha=linha),
        )

    raise SpedRegistroDesconhecido(tipo, linha[:200].decode("ascii", errors="replace"))
