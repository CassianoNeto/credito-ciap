"""Maquina de estados do processamento por empresa.

Estados explicitos no dominio (ver `.opencode/rules/01-arquitetura-microservicos.md`):

    NA_FILA -> LENDO_SPED -> PARSEANDO_SPED -> LENDO_XML -> CRUZANDO_XML
            -> CALCULANDO_CIAP -> CONCLUIDA
            (qualquer) -> COM_ALERTA | ERRO

Desde a Spec 01 (ingestion com granularidade individual), o worker pode
receber jobs **SPED-only** ou **XML-only**. As transicoes abaixo foram
ampliadas para permitir pular etapas de um tipo quando nao ha arquivos
daquele tipo:
* `PARSEANDO_SPED -> CALCULANDO_CIAP` (sem XML)
* `NA_FILA -> LENDO_XML` (XML-only)

Uma transicao invalida **nunca** vira update direto no banco: levanta
`TransicaoDeStatusInvalida`.
"""

from __future__ import annotations

from contracts.eventos.processamento import EtapaProcessamento

from domain.exceptions.processamento import TransicaoDeStatusInvalida

_FIM: frozenset[EtapaProcessamento] = frozenset()

TRANSICOES: dict[EtapaProcessamento, frozenset[EtapaProcessamento]] = {
    EtapaProcessamento.NA_FILA: frozenset(
        {
            EtapaProcessamento.LENDO_SPED,
            EtapaProcessamento.LENDO_XML,
            EtapaProcessamento.COM_ALERTA,
            EtapaProcessamento.ERRO,
        }
    ),
    EtapaProcessamento.LENDO_SPED: frozenset(
        {EtapaProcessamento.PARSEANDO_SPED, EtapaProcessamento.COM_ALERTA, EtapaProcessamento.ERRO}
    ),
    EtapaProcessamento.PARSEANDO_SPED: frozenset(
        {
            EtapaProcessamento.LENDO_XML,
            EtapaProcessamento.CRUZANDO_XML,
            EtapaProcessamento.CALCULANDO_CIAP,
            EtapaProcessamento.COM_ALERTA,
            EtapaProcessamento.ERRO,
        }
    ),
    EtapaProcessamento.LENDO_XML: frozenset(
        {EtapaProcessamento.CRUZANDO_XML, EtapaProcessamento.COM_ALERTA, EtapaProcessamento.ERRO}
    ),
    EtapaProcessamento.CRUZANDO_XML: frozenset(
        {
            EtapaProcessamento.CALCULANDO_CIAP,
            EtapaProcessamento.CONCLUIDA,
            EtapaProcessamento.COM_ALERTA,
            EtapaProcessamento.ERRO,
        }
    ),
    EtapaProcessamento.CALCULANDO_CIAP: frozenset(
        {EtapaProcessamento.CONCLUIDA, EtapaProcessamento.COM_ALERTA, EtapaProcessamento.ERRO}
    ),
    EtapaProcessamento.CONCLUIDA: _FIM,
    EtapaProcessamento.COM_ALERTA: _FIM,
    EtapaProcessamento.ERRO: _FIM,
}


def pode_transicionar(de_atual: EtapaProcessamento, para: EtapaProcessamento) -> bool:
    """Informa se a transicao e permitida."""
    return para in TRANSICOES.get(de_atual, _FIM)


def exigir_transicao(de_atual: EtapaProcessamento, para: EtapaProcessamento) -> None:
    """Levanta `TransicaoDeStatusInvalida` quando a transicao nao e permitida."""
    if not pode_transicionar(de_atual, para):
        raise TransicaoDeStatusInvalida(de_atual.value, para.value)


TIPO_XML = "XML_ENTRADA"
TIPO_SPED = "SPED_FISCAL"


def etapas_do_ciclo(tipos_arquivo: tuple[str, ...]) -> tuple[EtapaProcessamento, ...]:
    """Sequencia de etapas do ciclo, conforme os arquivos ingeridos.

    * Sem XML de entrada, as etapas de leitura e cruzamento de XML sao
      dispensadas (ciclo SPED-only: LENDO_SPED -> PARSEANDO_SPED -> CALCULANDO_CIAP).
    * Sem SPED Fiscal, o ciclo comeca em LENDO_XML (ciclo XML-only).
    * Com ambos, ciclo completo.
    """
    etapas: list[EtapaProcessamento] = []
    if TIPO_SPED in tipos_arquivo:
        etapas.extend([EtapaProcessamento.LENDO_SPED, EtapaProcessamento.PARSEANDO_SPED])
    if TIPO_XML in tipos_arquivo:
        etapas.extend([EtapaProcessamento.LENDO_XML, EtapaProcessamento.CRUZANDO_XML])
    etapas.append(EtapaProcessamento.CALCULANDO_CIAP)
    return tuple(etapas)
