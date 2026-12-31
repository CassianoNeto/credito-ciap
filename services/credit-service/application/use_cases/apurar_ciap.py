"""Caso de uso de apuracao do credito de ICMS sobre imobilizado (CIAP 1/48).

Fluxo da apuracao de uma competencia:

    SaldoAnterior -> (entradas) -> (perdas) -> (estornos) -> SaldoFinal

As entradas, perdas e estornos sao apurados a partir dos registros do
Bloco G do SPED Fiscal (0300, G110, G125) obtidos do sped-service; o saldo
anterior vem da propria apuracao da competencia precedente.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from decimal import Decimal

from application.dto.apuracao_dto import (
    ApurarCiapComando,
    ApurarCiapResultado,
    DivergenciaConciliacao,
    ResultadoApuracaoBens,
)
from application.ports.credito import (
    BemSped,
    FonteMovimentacoesSped,
    RepositorioApuracaoCiap,
    RepositorioParametrosTributarios,
    SaldoSpedG110,
)
from application.services.apurar_bens import ApurarBens
from domain.constantes import TOLERANCIA_CONCILIACAO, TOTAL_PARCELAS_CIAP
from domain.entities.movimentacao_bem import MovimentacaoBem
from domain.entities.saldo_ciap import SaldoCiap
from domain.exceptions.credito import ParametroTributarioNaoEncontrado
from domain.services.calcular_rateio import CalcularRateio
from domain.services.verificar_limite import VerificarLimiteApropriacao
from domain.value_objects.competencia import Competencia
from domain.value_objects.limite_apropriacao import LimiteApropriacao

logger = logging.getLogger(__name__)

ZERO = Decimal("0.00")


class ApurarCiapUseCase:
    """Apura o credito de ICMS sobre imobilizado de uma empresa numa competencia."""

    def __init__(
        self,
        *,
        fonte_sped: FonteMovimentacoesSped,
        parametros: RepositorioParametrosTributarios,
        repositorio: RepositorioApuracaoCiap,
    ) -> None:
        self._fonte_sped = fonte_sped
        self._parametros = parametros
        self._repositorio = repositorio
        self._calcular_rateio = CalcularRateio()
        self._verificar_limite = VerificarLimiteApropriacao()
        self._apurar_bens = ApurarBens()

    async def execute(self, comando: ApurarCiapComando) -> ApurarCiapResultado:
        """Apura o credito da competencia e persiste o resultado."""
        competencia = comando.competencia
        janela_inicio = competencia.mais_meses(-(TOTAL_PARCELAS_CIAP - 1))

        saldo_anterior = await self._saldo_anterior(comando.cnpj, competencia)
        movimentos, bens, saldos_declarados = await self._carregar_bloco_g(
            comando.cnpj, janela_inicio, competencia
        )

        apuracao = self._apurar_bens.apurar(
            movimentos=movimentos,
            bens=bens,
            competencia=competencia,
        )
        limite = await self._limite_vigente(comando)

        saldo = self._montar_saldo(comando, saldo_anterior, apuracao)
        excedeu, avisos_limite = self._verificar_limite.verificar(
            saldo_final=saldo.saldo_final,
            regime=comando.regime,
            limite=limite,
        )
        saldo = replace(
            saldo,
            limite_apropriacao=limite.valor if limite is not None else None,
            excedeu_limite=excedeu,
        )

        conciliacao = self._conciliar(saldos_declarados, apuracao.entradas)
        avisos = self._reunir_avisos(apuracao.avisos, avisos_limite, conciliacao)

        await self._repositorio.salvar_saldo(saldo)
        await self._repositorio.salvar_parcelas(comando.cnpj, apuracao.parcelas_apropriadas)

        logger.info(
            "credito apurado",
            extra={
                "cnpj": comando.cnpj,
                "competencia": str(competencia),
                "saldo_final": str(saldo.saldo_final),
                "entradas": str(apuracao.entradas),
                "estornos": str(apuracao.estornos),
                "perdas": str(apuracao.perdas),
                "parcelas": len(apuracao.parcelas_apropriadas),
                "excedeu_limite": excedeu,
            },
        )

        return ApurarCiapResultado(
            cnpj=comando.cnpj,
            competencia_inicial=janela_inicio,
            competencia_final=competencia,
            saldo=saldo,
            parcelas=apuracao.parcelas_apropriadas,
            indice_participacao_medio=apuracao.indice_participacao_medio,
            tempo_apropriacao_meses=limite.meses_apropriacao if limite is not None else 48,
            avisos=avisos,
            conciliacao=conciliacao,
        )

    async def _saldo_anterior(self, cnpj: str, competencia: Competencia) -> Decimal:
        """Saldo apurado na competencia precedente (zero se nunca apurado)."""
        saldo = await self._repositorio.obter_saldo(cnpj=cnpj, competencia=competencia.anterior())
        if saldo is None:
            return ZERO
        return saldo.saldo_final

    async def _carregar_bloco_g(
        self, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[tuple[MovimentacaoBem, ...], tuple[BemSped, ...], tuple[SaldoSpedG110, ...]]:
        """Busca no sped-service os registros do Bloco G da janela de rateio."""
        movimentos = await self._fonte_sped.obter_movimentacoes(cnpj=cnpj, de=de, ate=ate)
        bens = await self._fonte_sped.obter_bens(cnpj=cnpj, de=de, ate=ate)
        saldos = await self._fonte_sped.obter_saldos(cnpj=cnpj, de=ate, ate=ate)
        return movimentos, bens, saldos

    async def _limite_vigente(self, comando: ApurarCiapComando) -> LimiteApropriacao | None:
        """Limite de apropriacao vigente, quando o regime tem limite.

        No regime Presumido a ausencia do parametro e erro explicito - nunca
        um limite zero silencioso (regra 02).
        """
        if not comando.regime.limita_apropriacao:
            return None
        limite = await self._parametros.obter_limite_apropriacao(
            uf=comando.uf,
            regime=comando.regime,
            data=comando.competencia.data,
        )
        if limite is None:
            raise ParametroTributarioNaoEncontrado(
                tipo="limite_apropriacao",
                uf=comando.uf,
                regime=comando.regime.value,
                data=str(comando.competencia.data),
            )
        return limite

    def _montar_saldo(
        self, comando: ApurarCiapComando, saldo_anterior: Decimal, apuracao: ResultadoApuracaoBens
    ) -> SaldoCiap:
        """Monta o saldo da competencia a partir dos totais apurados."""
        return SaldoCiap(
            cnpj=comando.cnpj,
            competencia=comando.competencia,
            saldo_anterior=saldo_anterior,
            entradas=apuracao.entradas,
            estornos=apuracao.estornos,
            perdas=apuracao.perdas,
            total_parcelas=len(apuracao.parcelas_apropriadas),
        )

    def _conciliar(
        self, saldos_declarados: tuple[SaldoSpedG110, ...], entradas: Decimal
    ) -> DivergenciaConciliacao | None:
        """Compara as entradas apuradas com o ICMS declarado no G110."""
        if not saldos_declarados:
            return None
        declarado = saldos_declarados[0].vl_icms
        return DivergenciaConciliacao(
            saldo_declarado=declarado,
            saldo_calculado=entradas,
            diferenca=entradas - declarado,
        )

    def _reunir_avisos(
        self,
        avisos_apuracao: tuple[str, ...],
        avisos_limite: tuple[str, ...],
        conciliacao: DivergenciaConciliacao | None,
    ) -> tuple[str, ...]:
        """Reune os avisos da apuracao, do limite e da conciliacao."""
        avisos = list(avisos_apuracao) + list(avisos_limite)
        if conciliacao is not None and not conciliacao.within_tolerancia:
            avisos.append(
                f"Divergencia de conciliacao no CIAP: apurado {conciliacao.saldo_calculado}, "
                f"declarado no G110 {conciliacao.saldo_declarado}, "
                f"diferenca {conciliacao.diferenca} "
                f"(tolerancia {TOLERANCIA_CONCILIACAO})."
            )
        return tuple(avisos)
