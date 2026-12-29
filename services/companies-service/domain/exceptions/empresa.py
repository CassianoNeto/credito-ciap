"""Excecoes de dominio do companies-service.

Erros de regra de negocio. Nunca devem carregar `HTTPException` nem codigo HTTP:
a traducao para HTTP acontece em `core/errors.py`.
"""

from __future__ import annotations


class ErroDominio(Exception):
    """Base de todos os erros de regra de negocio."""

    codigo: str = "ERRO_DOMINIO"

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class CnpjInvalido(ErroDominio):
    """CNPJ com formato ou digito verificador invalido."""

    codigo = "CNPJ_INVALIDO"


class EmpresaNaoEncontrada(ErroDominio):
    """Nenhuma empresa encontrada para o CNPJ informado."""

    codigo = "EMPRESA_NAO_ENCONTRADA"

    def __init__(self, cnpj: str) -> None:
        super().__init__(f"Empresa nao encontrada para o CNPJ {cnpj}")
        self.cnpj = cnpj


class EmpresaJaCadastrada(ErroDominio):
    """Ja existe uma empresa com o mesmo CNPJ."""

    codigo = "EMPRESA_JA_CADASTRADA"

    def __init__(self, cnpj: str) -> None:
        super().__init__(f"Ja existe empresa cadastrada com o CNPJ {cnpj}")
        self.cnpj = cnpj


class ParametroTributarioNaoEncontrado(ErroDominio):
    """Nao existe parametro tributario vigente para a combinacao consultada."""

    codigo = "PARAMETRO_TRIBUTARIO_NAO_ENCONTRADO"


class TransicaoDeStatusInvalida(ErroDominio):
    """Transicao de status de processamento que nao e permitida."""

    codigo = "TRANSICAO_DE_STATUS_INVALIDA"
