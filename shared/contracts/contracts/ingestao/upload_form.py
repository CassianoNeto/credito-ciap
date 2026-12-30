"""Contrato dos metadados enviados junto do arquivo em multipart/form-data.

O arquivo binario em si vem em `UploadFile` (FastAPI), fora do Pydantic.
Este modelo descreve apenas os campos textuais que viajam no mesmo form.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from contracts.ingestao.arquivo import TipoArquivo


class UploadArquivoForm(BaseModel):
    """Metadados do upload enviados como campos do multipart/form-data.

    Pre-condicoes:
    * `cnpj` aceita o valor formatado ou os 14 digitos; o dominio o normaliza.
    * `competencia` segue o formato canonico `AAAA-MM`.
    * `nome_original` e o nome do arquivo no cliente (nao precisa ser unico).
    """

    model_config = ConfigDict(str_strip_whitespace=True, frozen=True)

    cnpj: str = Field(
        min_length=14,
        max_length=18,
        description="CNPJ da empresa dona do arquivo (formatado ou 14 digitos).",
    )
    tipo: TipoArquivo = Field(description="Tipo do arquivo: SPED Fiscal ou XML de entrada.")
    competencia: str = Field(
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="Competencia do arquivo no formato 'AAAA-MM'.",
    )
    nome_original: str = Field(
        min_length=1,
        max_length=255,
        description="Nome original do arquivo no cliente.",
    )

    @field_validator("cnpj")
    @classmethod
    def _normalizar_cnpj(cls, valor: str) -> str:
        """Mantem o CNPJ como string; o dominio do ingestion normaliza para 14 digitos."""
        digitos = "".join(caractere for caractere in valor if caractere.isdigit())
        if len(digitos) != 14:
            raise ValueError("cnpj deve conter 14 digitos")
        return digitos
