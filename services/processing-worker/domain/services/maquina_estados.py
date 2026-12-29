"""Maquina de estados do processamento por empresa.

Estados explicitos no dominio (ver `.opencode/rules/01-arquitetura-microservicos.md`):

    NA_FILA -> LENDO_SPED -> PARSEANDO_SPED -> LENDO_XML -> CRUZANDO_XML
            -> CALCULANDO_CIAP -> CONCLUIDA
            (qualquer) -> COM_ALERTA | ERRO

Uma transicao invalida **nunca** vira update direto no banco: levanta
`TransicaoDeStatusInvalida`.
"""

from __future__ import annotations

from contracts.eventos.processamento import EtapaProcessamento

from domain.exceptions.processamento import TransicaoDeStatusInvalida

_FIM: frozenset[EtapaProcessamento] = frozenset()

TRANSICOES: dict[EtapaProcessamento, frozenset[EtapaProcessamento]] = {
    EtapaProcessamento.NA_FILA: frozenset(
        {EtapaProcessamento.LENDO_SPED, EtapaProcessamento.COM_ALERTA, EtapaProcessamento.ERRO}
    ),
    EtapaProcessamento.LENDO_SPED: frozenset(
        {EtapaProcessamento.PARSEANDO_SPED, EtapaProcessamento.COM_ALERTA, EtapaProcessamento.ERRO}
    ),
    EtapaProcessamento.PARSEANDO_SPED: frozenset(
        {
            EtapaProcessamento.LENDO_XML,
            EtapaProcessamento.CRUZANDO_XML,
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


def etapas_do_ciclo(tipos_arquivo: tuple[str, ...]) -> tuple[EtapaProcessamento, ...]:
    """Sequencia de etapas do ciclo, conforme os arquivos ingeridos.

    Sem XML de entrada nao ha o que cruzar: as etapas de leitura e cruzamento
    de XML sao dispensadas.
    """
    etapas = [EtapaProcessamento.LENDO_SPED, EtapaProcessamento.PARSEANDO_SPED]
    if TIPO_XML in tipos_arquivo:
        etapas.extend([EtapaProcessamento.LENDO_XML, EtapaProcessamento.CRUZANDO_XML])
    etapas.append(EtapaProcessamento.CALCULANDO_CIAP)
    return tuple(etapas)
