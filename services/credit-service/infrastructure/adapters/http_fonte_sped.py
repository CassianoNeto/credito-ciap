"""Adapter HTTP que obtem os registros do Bloco G no sped-service.

O credit-service **nunca** acessa o banco do sped-service: a comunicacao
entre servicos e por HTTP (regra 01). Este adapter traduz a resposta do
`GET /api/v1/sped/{cnpj}/bens` nas entidades de dominio.

Codigo de movimentacao desconhecido e **recusado** (regra 09): nunca
ignorado em silencio, porque o efeito de cada codigo no calculo 1/48 e
diferente.
"""

from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, Field

from application.ports.credito import BemSped, SaldoSpedG110
from domain.entities.movimentacao_bem import MovimentacaoBem
from domain.exceptions.credito import ApuracaoInconsistente
from domain.value_objects.competencia import Competencia
from domain.value_objects.tipo_movimentacao import TipoMovimentacaoCiap

logger = logging.getLogger(__name__)


class _BemCadastro(BaseModel):
    """Bem do Bloco 0300, como devolvido pelo sped-service."""

    model_config = ConfigDict(frozen=True)

    cod_ind_bem: str
    vl_item: Decimal


class _BemMovimento(BaseModel):
    """Movimentacao do Bloco G125, como devolvida pelo sped-service."""

    model_config = ConfigDict(frozen=True)

    cod_ind_bem: str
    tipo_mov: str
    dt_mov: date
    vl_imob_icms_op: Decimal = Field(default=Decimal("0"))


class _CiapSaldo(BaseModel):
    """Coeficientes do Bloco G110, como devolvidos pelo sped-service."""

    model_config = ConfigDict(frozen=True)

    competencia: str
    vl_bc_tot: Decimal
    vl_icms: Decimal


class _BensCnpj(BaseModel):
    """Resposta do endpoint de bens do sped-service."""

    model_config = ConfigDict(frozen=True)

    cnpj: str
    competencia: str
    bens_cadastro: tuple[_BemCadastro, ...] = ()
    movimentos: tuple[_BemMovimento, ...] = ()
    saldos_ciap: tuple[_CiapSaldo, ...] = ()


class HttpFonteMovimentacoesSped:
    """Fonte do Bloco G via HTTP, talking com o sped-service."""

    def __init__(self, cliente: httpx.AsyncClient, url_base: str) -> None:
        self._cliente = cliente
        self._url_base = url_base.rstrip("/")

    async def obter_movimentacoes(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[MovimentacaoBem, ...]:
        """Movimentacoes G125 do intervalo informado."""
        respostas = await self._consultar_competencias(cnpj, de, ate)
        movimentos: list[MovimentacaoBem] = []
        for resposta in respostas:
            for movimento in resposta.movimentos:
                movimentos.append(self._converter_movimento(movimento))
        return tuple(movimentos)

    async def obter_bens(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[BemSped, ...]:
        """Bens cadastrados no Bloco 0300 do intervalo informado."""
        respostas = await self._consultar_competencias(cnpj, de, ate)
        bens: dict[str, BemSped] = {}
        for resposta in respostas:
            for bem in resposta.bens_cadastro:
                bens[bem.cod_ind_bem] = BemSped(
                    cod_ind_bem=bem.cod_ind_bem,
                    valor_total=bem.vl_item,
                )
        return tuple(bens.values())

    async def obter_saldos(
        self, *, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[SaldoSpedG110, ...]:
        """Coeficientes de creditamento G110 do intervalo informado."""
        respostas = await self._consultar_competencias(cnpj, de, ate)
        saldos: list[SaldoSpedG110] = []
        for resposta in respostas:
            for saldo in resposta.saldos_ciap:
                saldos.append(
                    SaldoSpedG110(
                        competencia=Competencia.de_texto(saldo.competencia),
                        vl_bc_tot=saldo.vl_bc_tot,
                        vl_icms=saldo.vl_icms,
                    )
                )
        return tuple(saldos)

    async def _consultar_competencias(
        self, cnpj: str, de: Competencia, ate: Competencia
    ) -> tuple[_BensCnpj, ...]:
        """Consulta o sped-service em cada competencia do intervalo."""
        respostas = [
            await self._consultar(cnpj, competencia) for competencia in _competencias(de, ate)
        ]
        return tuple(respostas)

    async def _consultar(self, cnpj: str, competencia: Competencia) -> _BensCnpj:
        """Consulta o endpoint de bens de uma competencia."""
        url = f"{self._url_base}/api/v1/sped/{cnpj}/bens"
        parametros = {"competencia": str(competencia)}
        try:
            resposta = await self._cliente.get(url, params=parametros)
            resposta.raise_for_status()
        except httpx.HTTPStatusError as erro:
            logger.exception(
                "falha ao consultar bens no sped-service",
                extra={"cnpj": cnpj, "competencia": str(competencia)},
            )
            raise ApuracaoInconsistente(
                f"sped-service respondeu {erro.response.status_code} para {cnpj} "
                f"na competencia {competencia}"
            ) from erro
        except httpx.HTTPError as erro:
            logger.exception(
                "falha de rede ao consultar bens no sped-service",
                extra={"cnpj": cnpj, "competencia": str(competencia)},
            )
            raise ApuracaoInconsistente(
                f"sped-service indisponivel para {cnpj} na competencia {competencia}"
            ) from erro

        dados: Any = resposta.json()
        return _BensCnpj.model_validate(dados)

    def _converter_movimento(self, movimento: _BemMovimento) -> MovimentacaoBem:
        """Converte o movimento do SPED na entidade de dominio."""
        try:
            tipo = TipoMovimentacaoCiap(movimento.tipo_mov)
        except ValueError as erro:
            raise ApuracaoInconsistente(
                f"tipo de movimentacao desconhecido no Bloco G: {movimento.tipo_mov!r} "
                f"(bem {movimento.cod_ind_bem})"
            ) from erro

        return MovimentacaoBem(
            cod_ind_bem=movimento.cod_ind_bem,
            tipo=tipo,
            data=movimento.dt_mov,
            competencia=Competencia.de_data(movimento.dt_mov),
            valor_icms=movimento.vl_imob_icms_op,
        )


def _competencias(de: Competencia, ate: Competencia) -> list[Competencia]:
    """Lista das competencias do intervalo, inclusive as pontas."""
    if ate < de:
        return []
    total = de.meses_ate(ate) + 1
    return [de.mais_meses(deslocamento) for deslocamento in range(total)]


__all__ = ["HttpFonteMovimentacoesSped"]
