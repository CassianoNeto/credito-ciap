"""DTOs de entrada e saida dos casos de uso do sped-service.

Dataclasses puras: sem Pydantic, sem SQLAlchemy e sem dependencia de
framework. A camada de aplicacao nao conhece HTTP nem banco.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

from contracts.sped.processar_response import ErroProcessamento
from contracts.sped.registros import (
    Registro0000,
    Registro0300,
    Registro0305,
    RegistroC100,
    RegistroC170,
    RegistroG110,
    RegistroG125,
    RegistroG130,
)


@dataclass(frozen=True, slots=True)
class ParsearArquivoSpedComando:
    """Entrada do caso de uso `ParsearArquivoSpedUseCase`.

    `arquivo_bytes` e um Iterable[bytes] aberto pelo chamador. Pode ser
    um `BufferedReader` (arquivo real) ou um `BytesIO` (teste).
    """

    cnpj: str
    competencia: str
    arquivo_bytes: Iterable[bytes]
    trace_id: str | None = None


@dataclass(frozen=True, slots=True)
class ParsearArquivoSpedResultado:
    """Saida do caso de uso de parse."""

    cnpj: str
    competencia: str
    versao_final: int
    itens_total: int
    itens_processados: int
    erros: list[ErroProcessamento] = field(default_factory=list)
    mensagem: str = "Arquivo SPED processado"


@dataclass(frozen=True, slots=True)
class LotePersistenciaSped:
    """Lote de registros para gravacao em uma unica transacao.

    Cada lista contem registros de um tipo especifico. O caso de uso
    preenche o lote em memoria (ate o limite configurado) e o adapter
    `RepositorioRegistrosSped` faz o `executemany` em transacao unica.
    """

    registros_0000: list[Registro0000] = field(default_factory=list)
    bens_cadastro: list[Registro0300] = field(default_factory=list)
    bens_componentes: list[Registro0305] = field(default_factory=list)
    ciap_saldos: list[RegistroG110] = field(default_factory=list)
    bens_movimentos: list[RegistroG125] = field(default_factory=list)
    vinculos_bem_nfe: list[RegistroG130] = field(default_factory=list)
    notas_entrada: list[RegistroC100] = field(default_factory=list)
    notas_entrada_itens: list[RegistroC170] = field(default_factory=list)

    def limpar(self) -> None:
        """Limpa todos os buffers (apos flush bem-sucedido)."""
        self.registros_0000.clear()
        self.bens_cadastro.clear()
        self.bens_componentes.clear()
        self.ciap_saldos.clear()
        self.bens_movimentos.clear()
        self.vinculos_bem_nfe.clear()
        self.notas_entrada.clear()
        self.notas_entrada_itens.clear()

    def vazio(self) -> bool:
        """Informa se todos os buffers estao vazios."""
        return not (
            self.registros_0000
            or self.bens_cadastro
            or self.bens_componentes
            or self.ciap_saldos
            or self.bens_movimentos
            or self.vinculos_bem_nfe
            or self.notas_entrada
            or self.notas_entrada_itens
        )


@dataclass(frozen=True, slots=True)
class ObterBensCnpjComando:
    """Entrada do caso de uso de consulta de bens por CNPJ."""

    cnpj: str
    competencia: str


@dataclass(frozen=True, slots=True)
class BemCadastroResumo:
    """Resumo de um bem cadastrado (Bloco 0300) para consulta."""

    cod_ind_bem: str
    descr_item: str
    tip_item: str
    ncm: str | None
    vl_item: str  # serializado como string para preservar precisao


@dataclass(frozen=True, slots=True)
class BemMovimentoResumo:
    """Resumo de uma movimentacao (Bloco G125) para consulta."""

    cod_ind_bem: str
    tipo_mov: str
    dt_mov: date
    vl_imob_icms_op: str


@dataclass(frozen=True, slots=True)
class CiapSaldoResumo:
    """Resumo do saldo CIAP (Bloco G110) para consulta."""

    competencia: str
    vl_bc_tot: str
    vl_icms: str
    cod_pis: str
    cod_cofins: str


@dataclass(frozen=True, slots=True)
class BensCnpjResultado:
    """Saida do caso de uso de consulta de bens por CNPJ."""

    cnpj: str
    competencia: str
    bens_cadastro: tuple[BemCadastroResumo, ...]
    movimentos: tuple[BemMovimentoResumo, ...]
    saldos_ciap: tuple[CiapSaldoResumo, ...]


__all__ = [
    "BemCadastroResumo",
    "BemMovimentoResumo",
    "BensCnpjResultado",
    "CiapSaldoResumo",
    "Iterable",
    "LotePersistenciaSped",
    "ObterBensCnpjComando",
    "ParsearArquivoSpedComando",
    "ParsearArquivoSpedResultado",
]
