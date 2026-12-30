"""Entidade de dominio: lote de XMLs agrupados por `cnpj` + `competencia`.

Cada lote e um manifesto que agrega varios `Arquivo` (todos `XML_ENTRADA`)
para serem processados como uma unica mensagem na fila. A idempotencia do
lote se da por `idempotency_key`, calculada como o sha256 da concatenacao
ordenada dos sha256 dos arquivos.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime

from contracts.ingestao.arquivo import StatusArquivo, TipoArquivo

from domain.entities.arquivo import Arquivo
from domain.value_objects.cnpj import CNPJ
from domain.value_objects.competencia import Competencia

_TIPO_ESPERADO = TipoArquivo.XML_ENTRADA


@dataclass(frozen=True)
class LoteXml:
    """Lote de XMLs do mesmo `cnpj` + `competencia`.

    A ordem dos arquivos no manifesto e relevante para o
    `idempotency_key`: dois lotes com os mesmos arquivos em ordem diferente
    sao considerados iguais. A ordenacao canonica e por `storage_key`.
    """

    id: str
    cnpj: CNPJ
    competencia: Competencia
    arquivos: tuple[Arquivo, ...]
    idempotency_key: str
    criado_em: datetime

    def __post_init__(self) -> None:
        if not self.arquivos:
            raise ValueError("LoteXml deve conter ao menos um arquivo")
        for arquivo in self.arquivos:
            if arquivo.tipo is not _TIPO_ESPERADO:
                raise ValueError(
                    f"LoteXml so aceita arquivos do tipo {_TIPO_ESPERADO.value}, "
                    f"recebido {arquivo.tipo.value}"
                )
            if arquivo.cnpj != self.cnpj:
                raise ValueError(
                    f"Arquivo {arquivo.id} pertence a CNPJ {arquivo.cnpj}, "
                    f"diferente do lote {self.cnpj}"
                )
            if arquivo.competencia != self.competencia:
                raise ValueError(
                    f"Arquivo {arquivo.id} e da competencia {arquivo.competencia}, "
                    f"diferente do lote {self.competencia}"
                )

    @property
    def quantidade(self) -> int:
        """Quantidade de arquivos no lote."""
        return len(self.arquivos)

    def com_arquivos(self, arquivos: tuple[Arquivo, ...]) -> LoteXml:
        """Devolve nova instancia com os arquivos substituidos.

        Usado pelo caso de uso de consulta para reidratar o lote a partir
        do banco (onde a entidade foi persistida apenas com os `arquivo_id`s).
        """
        return replace(self, arquivos=arquivos)

    @property
    def status_agregado(self) -> StatusArquivo:
        """Status agregado do lote a partir dos status dos arquivos.

        Regras (deterministicas):
        * `PROCESSADO` se todos os arquivos estao `PROCESSADO`.
        * `ERRO` se todos estao `ERRO`.
        * `EM_PROCESSAMENTO` caso contrario (incluindo mistura de estados
          nao terminais).
        """
        statuses = {arquivo.status for arquivo in self.arquivos}
        if statuses == {StatusArquivo.PROCESSADO}:
            return StatusArquivo.PROCESSADO
        if statuses == {StatusArquivo.ERRO}:
            return StatusArquivo.ERRO
        return StatusArquivo.EM_PROCESSAMENTO
