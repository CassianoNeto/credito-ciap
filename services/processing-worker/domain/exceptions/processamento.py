"""Excecoes de dominio do processing-worker.

Erros de regra de negocio. Nunca carregam codigo HTTP: o worker nao e um
servico HTTP de dados.
"""

from __future__ import annotations


class ErroDominio(Exception):
    """Base de todos os erros de regra de negocio."""

    codigo: str = "ERRO_DOMINIO"

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class TransicaoDeStatusInvalida(ErroDominio):
    """Transicao de etapa que nao e permitida pela maquina de estados."""

    codigo = "TRANSICAO_DE_STATUS_INVALIDA"

    def __init__(self, etapa_atual: str, etapa_destino: str) -> None:
        super().__init__(f"Transicao invalida: {etapa_atual} -> {etapa_destino}")
        self.etapa_atual = etapa_atual
        self.etapa_destino = etapa_destino


class LockNaoAdquirido(ErroDominio):
    """Outro worker ja processa esta empresa."""

    codigo = "LOCK_NAO_ADQUIRIDO"

    def __init__(self, cnpj: str) -> None:
        super().__init__(f"Ja existe worker ativo para o CNPJ {cnpj}")
        self.cnpj = cnpj
