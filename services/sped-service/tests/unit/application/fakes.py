"""Fakes em memoria para os testes unitarios do sped-service."""

from __future__ import annotations

from datetime import UTC, datetime

from application.dto.sped_dto import (
    BemCadastroResumo,
    BemMovimentoResumo,
    CiapSaldoResumo,
    LotePersistenciaSped,
)
from application.ports.repositorio import (
    GeradorId,
    Relogio,
    RepositorioRegistrosSped,
)


class RepositorioRegistrosSpedFake(RepositorioRegistrosSped):
    """Implementa o port `RepositorioRegistrosSped` em memoria.

    Conta quantas vezes `flush` foi chamado e o total de registros
    processados. Substitui o SQLite para os testes de caso de uso.
    """

    def __init__(self) -> None:
        self.flushes: list[tuple[str, int]] = []
        self.limpezes: list[tuple[str, str]] = []
        self.bens_por_cnpj: dict[str, list[BemCadastroResumo]] = {}
        self.movs_por_cnpj: dict[str, list[BemMovimentoResumo]] = {}
        self.saldos_por_cnpj: dict[str, list[CiapSaldoResumo]] = {}
        self.limpar_falhar = False

    async def flush(self, cnpj: str, competencia: str, lote: LotePersistenciaSped) -> int:
        """Persiste (no fake) e devolve o total de itens do lote."""
        n = (
            len(lote.registros_0000)
            + len(lote.bens_cadastro)
            + len(lote.bens_componentes)
            + len(lote.ciap_saldos)
            + len(lote.bens_movimentos)
            + len(lote.vinculos_bem_nfe)
            + len(lote.notas_entrada)
            + len(lote.notas_entrada_itens)
        )
        self.flushes.append((cnpj, n))
        # Alimenta os mapas de consulta (para `listar_*`).
        for b in lote.bens_cadastro:
            self.bens_por_cnpj.setdefault(cnpj, []).append(
                BemCadastroResumo(
                    cod_ind_bem=b.cod_item,
                    descr_item=b.descr_item,
                    tip_item=b.tip_item,
                    ncm=b.ncm,
                    vl_item=str(b.vl_item),
                )
            )
        for m in lote.bens_movimentos:
            self.movs_por_cnpj.setdefault(cnpj, []).append(
                BemMovimentoResumo(
                    cod_ind_bem=m.cod_ind_bem,
                    tipo_mov=m.tipo_mov.value,
                    dt_mov=m.dt_mov,
                    vl_imob_icms_op=str(m.vl_imob_icms_op),
                )
            )
        for s in lote.ciap_saldos:
            self.saldos_por_cnpj.setdefault(cnpj, []).append(
                CiapSaldoResumo(
                    competencia=competencia,
                    vl_bc_tot=str(s.vl_bc_tot),
                    vl_icms=str(s.vl_icms),
                    cod_pis=s.cod_pis,
                    cod_cofins=s.cod_cofins,
                )
            )
        return n

    async def limpar_competencia(self, cnpj: str, competencia: str) -> int:
        """Simula `DELETE ... WHERE competencia = ?`."""
        if self.limpar_falhar:
            raise RuntimeError("limpar_competencia indisponivel")
        removidos = len(self.movs_por_cnpj.get(cnpj, []))
        removidos += len(self.saldos_por_cnpj.get(cnpj, []))
        self.movs_por_cnpj.pop(cnpj, None)
        self.saldos_por_cnpj.pop(cnpj, None)
        self.limpezes.append((cnpj, competencia))
        return removidos

    async def listar_bens(self, cnpj: str, competencia: str) -> tuple[BemCadastroResumo, ...]:
        return tuple(self.bens_por_cnpj.get(cnpj, []))

    async def listar_movimentos(
        self, cnpj: str, competencia: str
    ) -> tuple[BemMovimentoResumo, ...]:
        return tuple(self.movs_por_cnpj.get(cnpj, []))

    async def listar_saldos_ciap(self, cnpj: str, competencia: str) -> tuple[CiapSaldoResumo, ...]:
        saldos = self.saldos_por_cnpj.get(cnpj, [])
        return tuple(
            CiapSaldoResumo(
                competencia=s.competencia,
                vl_bc_tot=s.vl_bc_tot,
                vl_icms=s.vl_icms,
                cod_pis=s.cod_pis,
                cod_cofins=s.cod_cofins,
            )
            for s in saldos
        )


class RelogioFixo(Relogio):
    """Relogio que devolve sempre o mesmo instante (UTC)."""

    def __init__(self, instante: datetime | None = None) -> None:
        self._instante = instante or datetime(2026, 12, 30, 12, 0, tzinfo=UTC)

    def agora(self) -> datetime:
        return self._instante

    def fixar(self, instante: datetime) -> None:
        self._instante = instante


class GeradorIdSequencial(GeradorId):
    """Gerador de IDs sequenciais para teste (UUID v4 substituto)."""

    def __init__(self, prefixo: str = "id") -> None:
        self._n = 0
        self._prefixo = prefixo

    def novo(self) -> str:
        self._n += 1
        return f"{self._prefixo}-{self._n:08d}"


class BuscadorBytesArquivoFake:
    """Implementa o port `BuscadorBytesArquivo` em memoria.

    Devolve os bytes cadastrados em `pre_cadastrar`. Levanta
    `ArquivoSpedNaoEncontrado` quando a chave nao foi cadastrada.
    """

    def __init__(self) -> None:
        self._dados: dict[tuple[str, str], bytes] = {}

    def pre_cadastrar(self, cnpj: str, chave: str, conteudo: bytes) -> None:
        """Cadastra um par (cnpj, chave) -> bytes."""
        self._dados[(cnpj, chave)] = conteudo

    async def obter(self, cnpj: str, chave: str) -> bytes:
        """Devolve os bytes cadastrados ou levanta erro de dominio."""
        # Import local para evitar ciclo: tests/ -> application/ -> ?
        from domain.exceptions.sped import ArquivoSpedNaoEncontrado

        conteudo = self._dados.get((cnpj, chave))
        if conteudo is None:
            raise ArquivoSpedNaoEncontrado(cnpj=cnpj, chave=chave)
        return conteudo


__all__ = [
    "BuscadorBytesArquivoFake",
    "GeradorIdSequencial",
    "RelogioFixo",
    "RepositorioRegistrosSpedFake",
]
