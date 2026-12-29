"""Port de verificacao e geracao de hash de senha."""

from __future__ import annotations

from typing import Protocol


class VerificadorSenha(Protocol):
    """Compara senhas com o hash stored (argon2id)."""

    async def gerar(self, senha: str) -> str:
        """Devolve o hash da senha."""
        ...

    async def verificar(self, senha: str, hash_senha: str) -> bool:
        """Informa se a senha corresponde ao hash."""
        ...
