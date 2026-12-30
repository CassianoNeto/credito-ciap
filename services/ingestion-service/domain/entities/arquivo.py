"""Entidade de dominio: arquivo ingerido (SPED ou XML)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime

from contracts.ingestao.arquivo import StatusArquivo, TipoArquivo

from domain.exceptions.ingestao import TransicaoDeStatusInvalida
from domain.value_objects.cnpj import CNPJ
from domain.value_objects.competencia import Competencia

# Transicoes validas pela maquina de estados do arquivo.
# `COM_ALERTA` nao consta porque pertence ao processamento da empresa
# (`contracts/eventos/processamento.py`), nao ao ciclo do arquivo individual.
_TRANSICOES_VALIDAS: dict[StatusArquivo, frozenset[StatusArquivo]] = {
    StatusArquivo.RECEBIDO: frozenset({StatusArquivo.VALIDADO, StatusArquivo.ERRO}),
    StatusArquivo.VALIDADO: frozenset(
        {StatusArquivo.EM_PROCESSAMENTO, StatusArquivo.PROCESSADO, StatusArquivo.ERRO}
    ),
    StatusArquivo.EM_PROCESSAMENTO: frozenset({StatusArquivo.PROCESSADO, StatusArquivo.ERRO}),
    StatusArquivo.PROCESSADO: frozenset(),
    StatusArquivo.ERRO: frozenset({StatusArquivo.RECEBIDO}),  # permite reenvio
}


@dataclass(frozen=True)
class Arquivo:
    """Arquivo ingerido pelo ingestion-service.

    Imutavel: alteracoes produzem uma nova instancia via `com_*`.
    O estado (status) segue a maquina documentada em
    `.opencode/rules/04-dados-processamento.md` §"Ciclo de vida".
    """

    id: str
    cnpj: CNPJ
    tipo: TipoArquivo
    competencia: Competencia
    nome_original: str
    storage_key: str
    sha256: str
    tamanho_bytes: int
    status: StatusArquivo
    tentativas: int = 0
    erro_texto: str | None = None
    criado_em: datetime | None = None
    processado_em: datetime | None = None

    def __post_init__(self) -> None:
        if not self.nome_original.strip():
            raise ValueError("nome_original nao pode ser vazio")
        if self.tamanho_bytes <= 0:
            raise ValueError(f"tamanho_bytes deve ser positivo, recebido {self.tamanho_bytes}")
        if len(self.sha256) != 64 or any(c for c in self.sha256 if c not in "0123456789abcdef"):
            raise ValueError("sha256 deve ter 64 caracteres hexadecimais")
        if not self.storage_key.strip():
            raise ValueError("storage_key nao pode ser vazio")

    def com_status(
        self,
        novo_status: StatusArquivo,
        *,
        atualizado_em: datetime,
        erro_texto: str | None = None,
    ) -> Arquivo:
        """Devolve nova instancia com o status avancado pela maquina de estados."""
        if novo_status not in _TRANSICOES_VALIDAS[self.status]:
            raise TransicaoDeStatusInvalida(self.status.value, novo_status.value)
        return replace(
            self,
            status=novo_status,
            erro_texto=erro_texto if erro_texto is not None else self.erro_texto,
            processado_em=(
                atualizado_em
                if novo_status in (StatusArquivo.PROCESSADO, StatusArquivo.ERRO)
                else self.processado_em
            ),
        )

    def com_tentativa_incrementada(self) -> Arquivo:
        """Devolve nova instancia com `tentativas += 1`."""
        return replace(self, tentativas=self.tentativas + 1)
