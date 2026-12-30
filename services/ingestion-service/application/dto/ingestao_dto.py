"""DTOs de entrada e saida dos casos de uso do ingestion-service.

Dataclasses puras: sem Pydantic nem framework web, para que a camada de
aplicacao permane鏰 independente da camada HTTP/CLI.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime

from contracts.ingestao.arquivo import TipoArquivo

from domain.entities.arquivo import Arquivo
from domain.entities.lote_xml import LoteXml
from domain.value_objects.cnpj import CNPJ
from domain.value_objects.competencia import Competencia


@dataclass(frozen=True, slots=True)
class RegistrarArquivoComando:
    """Entrada do caso de uso de registro de um arquivo individual.

    Os bytes vem em `chunks` (AsyncIterator) e sao consumidos **uma unica
    vez** pelo caso de uso; o caller nao deve itera-los depois.
    """

    cnpj: CNPJ
    tipo: TipoArquivo
    competencia: Competencia
    nome_original: str
    chunks: AsyncIterator[bytes]
    tamanho_total: int | None = None  # Content-Length, se informado; usado para rejeitar cedo


@dataclass(frozen=True, slots=True)
class RegistrarArquivoResultado:
    """Saida do caso de uso de registro de um arquivo."""

    arquivo: Arquivo
    idempotente: bool  # True quando o arquivo ja existia (reenvio)


@dataclass(frozen=True, slots=True)
class RegistrarLoteXmlComando:
    """Entrada do caso de uso de registro de um lote de XMLs.

    O caller ja carregou cada arquivo (metadados + sha256 + bytes) e quer
    agrega-los num manifesto unico para publicar 1 job na fila.
    """

    cnpj: CNPJ
    competencia: Competencia
    arquivos: tuple[Arquivo, ...]


@dataclass(frozen=True, slots=True)
class RegistrarLoteXmlResultado:
    """Saida do caso de uso de registro de um lote XML."""

    lote: LoteXml
    idempotente: bool


@dataclass(frozen=True, slots=True)
class ObterArquivoResultado:
    """Saida do caso de uso de consulta de um arquivo por id."""

    arquivo: Arquivo | None


@dataclass(frozen=True, slots=True)
class ObterLoteResultado:
    """Saida do caso de uso de consulta de um lote por id."""

    lote: LoteXml | None


@dataclass(frozen=True, slots=True)
class JanelaRateLimit:
    """Janela deslizante de uploads por CNPJ para o `RateLimit`."""

    cnpj: str
    limite: int
    janela_segundos: int


@dataclass(frozen=True, slots=True)
class ExecucaoUpload:
    """Snapshot do instante em que o upload foi efetivamente aceito."""

    iniciado_em: datetime
