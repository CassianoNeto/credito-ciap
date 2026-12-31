"""Apuracao dos bens do Bloco G: entradas, perdas, estornos e parcelas.

Colaborador do caso de uso `ApurarCiapUseCase`. Recebe os registros do
SPED (0300, G125) e devolve os totais da competencia, usando os domain
services de rateio, parcelas, estorno e perda.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from application.dto.apuracao_dto import ResultadoApuracaoBens
from application.ports.credito import BemSped, ParcelaApurada
from domain.entities.bem_imobilizado import BemImobilizado
from domain.entities.movimentacao_bem import MovimentacaoBem
from domain.exceptions.credito import BemSemValorTotal
from domain.services.calcular_estorno import CalcularEstornoBaixa
from domain.services.calcular_parcelas import CalcularParcelasCiap
from domain.services.calcular_perda import CalcularPerdaParticipacao
from domain.services.calcular_rateio import CalcularRateio
from domain.value_objects.competencia import Competencia
from domain.value_objects.indice_participacao import SEIS_CASAS, IndiceParticipacao
from domain.value_objects.parcela_ciap import ParcelaCiap

ZERO = Decimal("0.00")


class ApurarBens:
    """Apura entradas, perdas, estornos e parcelas de um conjunto de bens."""

    def __init__(self) -> None:
        self._rateio = CalcularRateio()
        self._parcelas = CalcularParcelasCiap()
        self._estorno = CalcularEstornoBaixa()
        self._perda = CalcularPerdaParticipacao()

    def apurar(
        self,
        *,
        movimentos: tuple[MovimentacaoBem, ...],
        bens: tuple[BemSped, ...],
        competencia: Competencia,
    ) -> ResultadoApuracaoBens:
        """Apura a competencia a partir dos movimentos e do cadastro de bens."""
        valor_total_por_bem = {bem.cod_ind_bem: bem.valor_total for bem in bens}
        entradas_por_bem = self._entradas_por_bem(movimentos)
        saidas_por_bem = self._saidas_por_bem(movimentos)

        entradas = ZERO
        estornos = ZERO
        perdas = ZERO
        parcelas: list[ParcelaApurada] = []
        pesos_indice: list[tuple[Decimal, Decimal]] = []
        avisos: list[str] = []

        for cod_ind_bem, entrada in entradas_por_bem.items():
            bem = self._montar_bem(cod_ind_bem, entrada, valor_total_por_bem)
            parcelas_do_bem = self._parcelas.calcular(bem.credito_base, bem.data_aquisicao)

            entradas += bem.credito_base
            perdas += self._perda.calcular(credito_base=bem.credito_base, indice=bem.indice)
            parcelas.extend(
                self._parcelas_da_competencia(parcelas_do_bem, competencia, cod_ind_bem)
            )
            pesos_indice.append((bem.indice.valor, bem.credito_base))

            estornos_do_bem, avisos_do_bem = self._apurar_saidas(
                bem, parcelas_do_bem, saidas_por_bem.get(cod_ind_bem) or []
            )
            estornos += estornos_do_bem
            avisos.extend(avisos_do_bem)

        avisos.extend(self._avisar_saidas_sem_entrada(entradas_por_bem, saidas_por_bem))

        return ResultadoApuracaoBens(
            entradas=entradas,
            estornos=estornos,
            perdas=perdas,
            parcelas_apropriadas=tuple(parcelas),
            indice_participacao_medio=self._indice_medio(pesos_indice),
            avisos=tuple(avisos),
        )

    def _entradas_por_bem(
        self, movimentos: tuple[MovimentacaoBem, ...]
    ) -> dict[str, MovimentacaoBem]:
        """Primeira movimentacao que origina credito de cada bem.

        A mais antiga vale: e a data de aquisicao que faz o rateio 1/48
        correr.
        """
        entradas: dict[str, MovimentacaoBem] = {}
        for movimento in movimentos:
            if not movimento.tipo.gera_credito:
                continue
            atual = entradas.get(movimento.cod_ind_bem)
            if atual is None or movimento.data < atual.data:
                entradas[movimento.cod_ind_bem] = movimento
        return entradas

    def _saidas_por_bem(
        self, movimentos: tuple[MovimentacaoBem, ...]
    ) -> dict[str, list[MovimentacaoBem]]:
        """Saidas (BA, AT, PE, OT) agrupadas por bem."""
        saidas: dict[str, list[MovimentacaoBem]] = {}
        for movimento in movimentos:
            if not movimento.tipo.eh_saida:
                continue
            saidas.setdefault(movimento.cod_ind_bem, []).append(movimento)
        return saidas

    def _montar_bem(
        self,
        cod_ind_bem: str,
        entrada: MovimentacaoBem,
        valor_total_por_bem: dict[str, Decimal],
    ) -> BemImobilizado:
        """Monta o bem com o indice de participacao calculado."""
        valor_total = valor_total_por_bem.get(cod_ind_bem)
        if valor_total is None:
            raise BemSemValorTotal(cod_ind_bem)
        indice = IndiceParticipacao.calcular(entrada.valor_icms, valor_total)
        return BemImobilizado(
            cod_ind_bem=cod_ind_bem,
            valor_total=valor_total,
            valor_icms=entrada.valor_icms,
            data_aquisicao=entrada.data,
            indice=indice,
        )

    def _parcelas_da_competencia(
        self,
        parcelas: tuple[ParcelaCiap, ...],
        competencia: Competencia,
        cod_ind_bem: str,
    ) -> list[ParcelaApurada]:
        """Parcelas do bem que vencem na competencia apurada."""
        return [
            ParcelaApurada(
                numero=parcela.numero,
                valor=parcela.valor,
                competencia=parcela.competencia,
                codigo=cod_ind_bem,
            )
            for parcela in parcelas
            if parcela.competencia == competencia
        ]

    def _apurar_saidas(
        self,
        bem: BemImobilizado,
        parcelas_do_bem: tuple[ParcelaCiap, ...],
        saidas: list[MovimentacaoBem],
    ) -> tuple[Decimal, list[str]]:
        """Estorno de cada saida do bem, com o aviso correspondente."""
        if not saidas:
            return ZERO, []

        estornos = ZERO
        avisos: list[str] = []
        for saida in saidas:
            meses = self._rateio.meses_decorridos(bem.data_aquisicao, saida.competencia)
            saldo = self._rateio.saldo_remanescente(
                credito_base=bem.credito_base,
                parcelas=parcelas_do_bem,
                competencia=saida.competencia,
            )
            estorno = self._estorno.calcular(
                saldo_remanescente=saldo,
                indice=bem.indice,
                meses_restantes=self._rateio.meses_restantes(meses),
                estorno_total=saida.tipo.estorno_total,
            )
            estornos += estorno
            avisos.append(
                f"Estorno do bem {bem.cod_ind_bem} ({saida.tipo.value}) em "
                f"{saida.competencia}: {estorno}."
            )
        return estornos, avisos

    def _avisar_saidas_sem_entrada(
        self,
        entradas_por_bem: dict[str, MovimentacaoBem],
        saidas_por_bem: dict[str, list[MovimentacaoBem]],
    ) -> list[str]:
        """Sinaliza saidas de bens cuja aquisicao esta fora da janela de rateio.

        O rateio dura 48 meses e a janela cobre exatamente esse periodo: um
        bem sem entrada na janela ja cumpriu o rateio (ou foi adquirido
        antes dela), e o estorno e zero - mas o evento fica registrado.
        """
        return [
            f"Saida do bem {cod_ind_bem} ({saidas[0].tipo.value}) em "
            f"{saidas[0].competencia} sem entrada na janela de rateio: "
            "estorno zero."
            for cod_ind_bem, saidas in saidas_por_bem.items()
            if cod_ind_bem not in entradas_por_bem
        ]

    def _indice_medio(self, pesos_indice: list[tuple[Decimal, Decimal]]) -> Decimal | None:
        """Media ponderada do indice de participacao pelo credito gerado."""
        total_peso = sum((peso for _, peso in pesos_indice), start=ZERO)
        if total_peso <= 0:
            return None
        soma = sum((indice * peso for indice, peso in pesos_indice), start=ZERO)
        return (soma / total_peso).quantize(SEIS_CASAS, rounding=ROUND_HALF_UP)
