"""Excecoes de dominio do api-gateway.

Erros de autorizacao e de comunicacao com servicos a jusante. **Nunca**
carregam codigo HTTP: a traducao acontece em `core/errors.py`.
"""

from __future__ import annotations


class ErroDominio(Exception):
    """Base de todos os erros de regra de negocio."""

    codigo: str = "ERRO_DOMINIO"

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class TokenInvalido(ErroDominio):
    """Token ausente, expirado ou com assinatura invalida."""

    codigo = "TOKEN_INVALIDO"

    def __init__(self, mensagem: str = "Token invalido") -> None:
        super().__init__(mensagem)


class PermissaoNegada(ErroDominio):
    """Usuario autenticado sem permissao para a rota."""

    codigo = "PERMISSAO_NEGADA"


class DestinoIndisponivel(ErroDominio):
    """O servico a jusante nao respondeu."""

    codigo = "DESTINO_INDISPONIVEL"

    def __init__(self, mensagem: str = "Servico a jusante indisponivel") -> None:
        super().__init__(mensagem)


class DestinoTimeout(ErroDominio):
    """O servico a jusante demorou demais para responder."""

    codigo = "DESTINO_TIMEOUT"
