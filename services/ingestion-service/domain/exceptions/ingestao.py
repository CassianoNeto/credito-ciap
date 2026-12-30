"""Excecoes de dominio do ingestion-service.

Erros de regra de negocio. Nenhum `HTTPException` aqui: a traducao para HTTP
acontece em `core/errors.py`, com `code` estavel por classe.
"""

from __future__ import annotations


class ErroDominio(Exception):
    """Base de todos os erros de regra de negocio do servico."""

    codigo: str = "ERRO_DOMINIO"

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class CnpjForaDoEscopo(ErroDominio):
    """O CNPJ enviado nao esta na carteira (escopo) do usuario autenticado."""

    codigo = "CNPJ_FORA_DO_ESCOPO"

    def __init__(self, cnpj: str) -> None:
        super().__init__(f"CNPJ {cnpj} fora do escopo do usuario")
        self.cnpj = cnpj


class FormatoArquivoInvalido(ErroDominio):
    """O arquivo nao corresponde ao formato declarado pelo tipo (SPED/XML).

    O dominio **rejeita** arquivos com raiz desconhecida ou sem o registro
    de abertura exigido. Erros de parser linha-a-linha ficam no sped/xml-service.
    """

    codigo = "FORMATO_ARQUIVO_INVALIDO"

    def __init__(self, motivo: str, *, trecho_inicial: str | None = None) -> None:
        mensagem = motivo if trecho_inicial is None else f"{motivo} (inicio: {trecho_inicial!r})"
        super().__init__(mensagem)
        self.motivo = motivo
        self.trecho_inicial = trecho_inicial


class ArquivoMuitoGrande(ErroDominio):
    """O arquivo excedeu o limite maximo de bytes permitido por upload."""

    codigo = "ARQUIVO_MUITO_GRANDE"

    def __init__(self, tamanho_bytes: int, limite_bytes: int) -> None:
        super().__init__(
            f"Arquivo com {tamanho_bytes} bytes excede o limite de {limite_bytes} bytes"
        )
        self.tamanho_bytes = tamanho_bytes
        self.limite_bytes = limite_bytes


class DestinoIndisponivel(ErroDominio):
    """O destino do arquivo (MinIO) nao esta acessivel no momento."""

    codigo = "DESTINO_INDISPONIVEL"

    def __init__(self, operacao: str, causa: str) -> None:
        super().__init__(f"{operacao} falhou no destino: {causa}")
        self.operacao = operacao
        self.causa = causa


class RateLimitExcedido(ErroDominio):
    """O CNPJ excedeu o limite de uploads por minuto."""

    codigo = "RATE_LIMIT_EXCEDIDO"

    def __init__(self, cnpj: str, limite: int, janela_segundos: int) -> None:
        super().__init__(f"CNPJ {cnpj} excedeu {limite} uploads em {janela_segundos} segundos")
        self.cnpj = cnpj
        self.limite = limite
        self.janela_segundos = janela_segundos


class EmpresaNaoCadastrada(ErroDominio):
    """O CNPJ nao consta no cadastro de empresas (companies-service)."""

    codigo = "EMPRESA_NAO_CADASTRADA"

    def __init__(self, cnpj: str) -> None:
        super().__init__(f"Empresa com CNPJ {cnpj} nao esta cadastrada na carteira")
        self.cnpj = cnpj


class TransicaoDeStatusInvalida(ErroDominio):
    """Transicao de status do arquivo que nao e permitida pela maquina de estados."""

    codigo = "TRANSICAO_DE_STATUS_INVALIDA"

    def __init__(self, status_atual: str, status_destino: str) -> None:
        super().__init__(f"Transicao invalida: {status_atual} -> {status_destino}")
        self.status_atual = status_atual
        self.status_destino = status_destino


class ArquivoNaoEncontrado(ErroDominio):
    """Nenhum arquivo encontrado com o id informado."""

    codigo = "ARQUIVO_NAO_ENCONTRADO"

    def __init__(self, arquivo_id: str) -> None:
        super().__init__(f"Arquivo {arquivo_id} nao encontrado")
        self.arquivo_id = arquivo_id


class LoteNaoEncontrado(ErroDominio):
    """Nenhum lote XML encontrado com o id informado."""

    codigo = "LOTE_NAO_ENCONTRADO"

    def __init__(self, lote_id: str) -> None:
        super().__init__(f"Lote {lote_id} nao encontrado")
        self.lote_id = lote_id
