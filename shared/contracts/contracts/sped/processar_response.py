"""Contratos HTTP do sped-service.

Entrada/saida do endpoint POST /api/v1/sped/arquivos/{arquivo_id}/processar.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ProcessarArquivoSpedRequest(BaseModel):
    """Entrada do endpoint de processamento.

    O `arquivo_id` e recebido no path; os demais campos sao validados no body
    para manter o contrato versionado e testavel.
    """

    model_config = ConfigDict(frozen=True)

    cnpj: str = Field(min_length=14, max_length=14, description="CNPJ do declarante (14 digitos)")
    competencia: str = Field(
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="Competencia do arquivo no formato 'AAAA-MM'",
    )
    storage_key: str = Field(min_length=1, description="Chave do arquivo no MinIO")
    trace_id: str | None = Field(default=None, description="ID de correlacao de logs")


class ErroProcessamento(BaseModel):
    """Erro nao-abortivo encontrado durante o parse.

    Erros abortivos (registro desconhecido, formato invalido, CNPJ divergente)
    sao lancados como excecao de dominio e traduzidos em HTTP pelo handler
    global. Os erros listados aqui nao interrompem o processamento.
    """

    model_config = ConfigDict(frozen=True)

    linha: int | None = Field(default=None, description="Numero da linha no arquivo (1-based)")
    codigo: str = Field(description="Codigo estavel do erro, em SNAKE_CASE")
    mensagem: str = Field(description="Mensagem em portugues")
    trecho: str | None = Field(
        default=None, max_length=200,
        description="Trecho inicial da linha para debug",
    )


class ProcessarArquivoSpedResponse(BaseModel):
    """Saida do processamento do arquivo SPED."""

    model_config = ConfigDict(frozen=True)

    arquivo_id: str = Field(description="ID do arquivo processado")
    cnpj: str = Field(min_length=14, max_length=14)
    competencia: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    versao_final: int = Field(
        ge=0,
        description="Sequencia final do arquivo (ultimo numero de linha processado)",
    )
    itens_total: int = Field(ge=0, description="Total de registros validos lidos")
    itens_processados: int = Field(ge=0, description="Total de registros persistidos")
    erros: list[ErroProcessamento] = Field(
        default_factory=list,
        description="Erros nao-abortivos (ex: chave NFe com DV invalido)",
    )
    mensagem: str = Field(description="Mensagem em portugues para o usuario")
