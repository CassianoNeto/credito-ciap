"""Excecoes de dominio do sped-service.

Erros de regra de negocio: registro desconhecido, formato invalido, CNPJ
divergente, chave NFe com DV invalido (este ultimo e nao-abortivo e
acumulado no response em vez de ser lancado).
"""

from __future__ import annotations


class ErroDominio(Exception):
    """Base de todos os erros de regra de negocio."""

    codigo: str = "ERRO_DOMINIO"

    def __init__(self, mensagem: str) -> None:
        super().__init__(mensagem)
        self.mensagem = mensagem


class SpedRegistroDesconhecido(ErroDominio):
    """Linha com tipo de registro nao reconhecido pelo parser.

    O projeto proibe ignorar registros desconhecidos em silencio (regra do
    sped/xpml service): a presenca de um tipo novo deve ser decisao
    consciente (atualizar o parser).
    """

    codigo = "SPED_REGISTRO_DESCONHECIDO"

    def __init__(self, tipo: str, trecho: str) -> None:
        super().__init__(f"Tipo de registro desconhecido: {tipo!r}")
        self.tipo = tipo
        self.trecho = trecho


class SpedFormatoInvalido(ErroDominio):
    """Linha com numero errado de pipes, encoding invalido ou campos obrigatorios faltando."""

    codigo = "SPED_FORMATO_INVALIDO"

    def __init__(self, motivo: str, *, trecho: str | None = None) -> None:
        mensagem = motivo if trecho is None else f"{motivo} (trecho: {trecho!r})"
        super().__init__(mensagem)
        self.motivo = motivo
        self.trecho = trecho


class CNPJNaoConfere(ErroDominio):
    """O CNPJ do registro 0000 diverge do CNPJ do request.

    Indica arquivo de outro CNPJ enviado por engano.
    """

    codigo = "CNPJ_NAO_CONFERE"

    def __init__(self, cnpj_request: str, cnpj_arquivo: str) -> None:
        super().__init__(
            f"CNPJ do arquivo ({cnpj_arquivo}) diverge do CNPJ do request ({cnpj_request})"
        )
        self.cnpj_request = cnpj_request
        self.cnpj_arquivo = cnpj_arquivo


class CNPJInvalido(ErroDominio):
    """CNPJ com formato ou DV invalido."""

    codigo = "CNPJ_INVALIDO"


class ChaveNfeInvalida(ErroDominio):
    """Chave de NF-e com DV modulo 11 invalido.

    Diferente de `SpedFormatoInvalido`: este erro e **nao-abortivo**. O
    parser registra a chave mas continua o processamento. Aparece apenas
    dentro de `ErroProcessamento` no response.
    """

    codigo = "CHAVE_NFE_INVALIDA"

    def __init__(self, chave: str) -> None:
        super().__init__(f"Chave de NF-e com DV invalido: {chave!r}")
        self.chave = chave


class CompetenciaInvalida(ErroDominio):
    """Competencia fora do padrao AAAA-MM."""

    codigo = "COMPETENCIA_INVALIDA"


class ArquivoSpedNaoEncontrado(ErroDominio):
    """Arquivo SPED nao encontrado no storage (MinIO) para o par CNPJ + chave."""

    codigo = "ARQUIVO_SPED_NAO_ENCONTRADO"

    def __init__(self, *, cnpj: str, chave: str) -> None:
        super().__init__(f"Arquivo SPED nao encontrado no storage (cnpj={cnpj}, chave={chave})")
        self.cnpj = cnpj
        self.chave = chave
