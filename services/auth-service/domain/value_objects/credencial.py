"""Value object: credencial apresentada no login."""

from __future__ import annotations

from dataclasses import dataclass

from domain.exceptions.autenticacao import CredencialIncompleta


@dataclass(frozen=True, slots=True)
class Credencial:
    """Usuario e senha em claro (transitorio: nunca e persistido)."""

    usuario: str
    senha: str

    def __post_init__(self) -> None:
        """Valida que os dois campos foram informados."""
        if not self.usuario.strip() or not self.senha:
            raise CredencialIncompleta()
