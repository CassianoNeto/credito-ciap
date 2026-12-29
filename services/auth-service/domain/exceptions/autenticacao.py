"""Excecoes de dominio do auth-service."""

from __future__ import annotations


class ErroDominio(Exception):
    """Base de todos os erros de regra de negocio."""

    codigo: str = "ERRO_DOMINIO"

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class CredenciaisInvalidas(ErroDominio):
    """Usuario inexistente, inativo ou senha incorreta.

    A mensagem e a mesma para todos os casos: nao revela **qual** parte
    falhou.
    """

    codigo = "CREDENCIAIS_INVALIDAS"

    def __init__(self) -> None:
        super().__init__("Usuario ou senha invalidos")


class CredencialIncompleta(ErroDominio):
    """Usuario ou senha nao informedos."""

    codigo = "CREDENCIAL_INCOMPLETA"

    def __init__(self) -> None:
        super().__init__("Informe usuario e senha")


class TokenInvalido(ErroDominio):
    """Token desconhecido ou ja revogado."""

    codigo = "TOKEN_INVALIDO"

    def __init__(self) -> None:
        super().__init__("Token invalido ou revogado")
