"""Caso de uso: consultar bens, movimentos e saldos CIAP por CNPJ/competencia.

Usado pelo endpoint de debug/dashboard. Apenas leitura - sem lock, sem
mutacao de estado.
"""

from __future__ import annotations

from application.dto.sped_dto import (
    BensCnpjResultado,
    ObterBensCnpjComando,
)
from application.ports.repositorio import RepositorioRegistrosSped


class ObterBensCnpjUseCase:
    """Devolve os bens cadastrados, movimentos e saldos CIAP do CNPJ."""

    def __init__(self, repositorio: RepositorioRegistrosSped) -> None:
        self._repositorio = repositorio

    async def execute(self, comando: ObterBensCnpjComando) -> BensCnpjResultado:
        """Lista os bens, movimentos e saldos CIAP do CNPJ na competencia."""
        bens = await self._repositorio.listar_bens(comando.cnpj, comando.competencia)
        movimentos = await self._repositorio.listar_movimentos(comando.cnpj, comando.competencia)
        saldos = await self._repositorio.listar_saldos_ciap(comando.cnpj, comando.competencia)
        return BensCnpjResultado(
            cnpj=comando.cnpj,
            competencia=comando.competencia,
            bens_cadastro=bens,
            movimentos=movimentos,
            saldos_ciap=saldos,
        )


__all__ = ["BensCnpjResultado", "ObterBensCnpjComando", "ObterBensCnpjUseCase"]
