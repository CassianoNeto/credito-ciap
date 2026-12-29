"""Caso de uso: emitir o token de acesso.

Fluxo: busca o usuario → confere a senha → emite o token. A falha e sempre a
mesma (`CREDENCIAIS_INVALIDAS`), para nao revelar se o usuario existe.
"""

from __future__ import annotations

import logging

from application.dto.token_dto import TokenEmitido
from application.ports.emissor_token import EmissorToken
from application.ports.repositorio_usuario import RepositorioUsuario
from application.ports.verificador_senha import VerificadorSenha
from domain.entities.usuario import Usuario
from domain.exceptions.autenticacao import CredenciaisInvalidas
from domain.value_objects.credencial import Credencial

logger = logging.getLogger(__name__)


class EmitirTokenUseCase:
    """Autentica o usuario e emite o token de acesso."""

    def __init__(
        self,
        repositorio: RepositorioUsuario,
        verificador: VerificadorSenha,
        emissor: EmissorToken,
    ) -> None:
        self._repositorio = repositorio
        self._verificador = verificador
        self._emissor = emissor

    async def execute(self, credencial: Credencial) -> TokenEmitido:
        """Autentica e devolve o token de acesso."""
        usuario = await self._repositorio.obter_por_usuario(credencial.usuario.strip())
        if usuario is None or not usuario.ativo:
            logger.warning("login recusado", extra={"usuario": credencial.usuario})
            raise CredenciaisInvalidas()

        senha_correta = await self._verificador.verificar(credencial.senha, usuario.hash_senha)
        if not senha_correta:
            logger.warning("senha incorreta", extra={"usuario": credencial.usuario})
            raise CredenciaisInvalidas()

        logger.info("login concluido", extra={"usuario": usuario.usuario, "usuario_id": usuario.id})
        return await self._emissor.emitir(usuario)


class RevogarTokenUseCase:
    """Revoga um token de acesso."""

    def __init__(self, emissor: EmissorToken) -> None:
        self._emissor = emissor

    async def execute(self, token: str) -> None:
        """Revoga o token informado."""
        if not token.strip():
            return
        await self._emissor.revogar(token)
        logger.info("token revogado")


class RegistrarUsuarioUseCase:
    """Cadastra (ou atualiza) um usuario do escritorio."""

    def __init__(self, repositorio: RepositorioUsuario, verificador: VerificadorSenha) -> None:
        self._repositorio = repositorio
        self._verificador = verificador

    async def execute(self, usuario: Usuario, *, senha: str) -> Usuario:
        """Grava o usuario com o hash da senha."""
        hash_senha = await self._verificador.gerar(senha)
        registrado = Usuario(
            id=usuario.id,
            usuario=usuario.usuario,
            nome=usuario.nome,
            hash_senha=hash_senha,
            papeis=usuario.papeis_efetivos,
            carteira_cnpjs=usuario.carteira_cnpjs,
            ativo=usuario.ativo,
        )
        await self._repositorio.salvar(registrado)
        logger.info("usuario registrado", extra={"usuario": registrado.usuario})
        return registrado
