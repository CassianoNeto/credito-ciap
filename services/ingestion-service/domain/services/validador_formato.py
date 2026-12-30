"""Validador de formato dos arquivos ingeridos.

Regras (declaradas em `docs/specs/01-ingestion-service.md`):
* `SPED_FISCAL`: os primeiros bytes decodificados como ASCII devem comecar
  com `|0000|` (registro de abertura do SPED Fiscal EFD ICMS/IPI).
* `XML_ENTRADA`: o conteudo deve conter uma das raizes conhecidas
  (`nfeProc`, `NFe`, `CTe`, `consultaLote`). Raiz desconhecida e
  **rejeitada** - o parser nao ignora silenciosamente (regra do projeto).

A validacao opera sobre um `bytes` ja materializado; o caso de uso
limita o tamanho durante o streaming antes de invocar este servico.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from contracts.ingestao.arquivo import TipoArquivo

from domain.exceptions.ingestao import FormatoArquivoInvalido

# Prefixo de abertura do SPED Fiscal EFD ICMS/IPI (registro 0000).
PREFIXO_SPED = b"|0000|"

# Raizes aceitas para XML de entrada. A busca e feita no inicio do conteudo
# (ignorando a declaracao XML opcional `<?xml ... ?>` e o whitespace).
RAIZES_XML_CONHECIDAS: tuple[str, ...] = ("nfeProc", "NFe", "CTe", "consultaLote")

# Tamanho maximo inspecionado do arquivo na validacao de formato. Para o
# SPED, apenas os primeiros bytes interessam; para o XML, ate 4 KB
# normalmente ja contem a raiz.
TAMANHO_INSPECAO_FORMAT: int = 4096

_RE_RAIZ_XML = re.compile(
    rb"<\s*(?P<raiz>nfeProc|NFe|CTe|consultaLote)\b",
    flags=re.IGNORECASE,
)


def validar_formato(tipo: TipoArquivo, conteudo: bytes) -> None:
    """Valida o formato minimo do arquivo conforme o `TipoArquivo`.

    Levanta `FormatoArquivoInvalido` quando o conteudo nao atende ao
    formato declarado. Regras detalhadas no modulo.
    """
    if tipo is TipoArquivo.SPED_FISCAL:
        _validar_sped(conteudo)
        return
    if tipo is TipoArquivo.XML_ENTRADA:
        _validar_xml(conteudo)
        return
    raise FormatoArquivoInvalido(f"Tipo desconhecido: {tipo!r}")


def _validar_sped(conteudo: bytes) -> None:
    """Confere que o SPED comeca com `|0000|` (registro 0000 do EFD ICMS/IPI)."""
    trecho = conteudo[: len(PREFIXO_SPED)]
    if trecho != PREFIXO_SPED:
        trecho_repr = trecho.decode("ascii", errors="replace")
        raise FormatoArquivoInvalido(
            "SPED deve iniciar com |0000|",
            trecho_inicial=trecho_repr,
        )


def _validar_xml(conteudo: bytes) -> None:
    """Confere que o XML tem uma das raizes conhecidas (`nfeProc`/`NFe`/`CTe`/`consultaLote`).

    A busca ignora a declaracao `<?xml ... ?>` e o whitespace. Raizes
    desconhecidas sao **rejeitadas** (regra do projeto).
    """
    amostra = conteudo[:TAMANHO_INSPECAO_FORMAT]
    match = _RE_RAIZ_XML.search(amostra)
    if match is None:
        trecho_repr = amostra.decode("utf-8", errors="replace").strip()[:200]
        raise FormatoArquivoInvalido(
            "XML deve ter uma das raizes conhecidas: " + ", ".join(RAIZES_XML_CONHECIDAS),
            trecho_inicial=trecho_repr,
        )


def extensoes_aceitas(tipo: TipoArquivo, extensoes: Iterable[str]) -> bool:
    """Confere se ao menos uma das extensoes declaradas e a esperada para o tipo.

    Util para validacao no router (Content-Disposition / nome_original).
    """
    from domain.services.limites_upload import EXTENSAO_POR_TIPO

    esperada = EXTENSAO_POR_TIPO[tipo]
    return any(extensao.lower().lstrip(".") == esperada for extensao in extensoes)
