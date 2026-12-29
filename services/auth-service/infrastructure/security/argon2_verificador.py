"""Verificador de senha com argon2id.

argon2id e o algoritmo recomendado do projeto: **nunca** MD5/SHA1.
"""

from __future__ import annotations

import asyncio

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

VERIFICADOR = PasswordHasher()


class Argon2VerificadorSenha:
    """Gera e verifica hashes de senha com argon2id."""

    async def gerar(self, senha: str) -> str:
        """Devolve o hash argon2id da senha."""
        return await asyncio.to_thread(VERIFICADOR.hash, senha)

    async def verificar(self, senha: str, hash_senha: str) -> bool:
        """Compara a senha com o hash; `False` quando nao corresponde."""
        try:
            await asyncio.to_thread(VERIFICADOR.verify, hash_senha, senha)
        except (VerificationError, InvalidHashError):
            return False
        return True
