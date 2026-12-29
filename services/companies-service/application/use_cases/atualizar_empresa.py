"""Caso de uso: atualizar os dados de uma empresa."""

from __future__ import annotations

from application.dto.empresa_dto import AtualizarEmpresaComando, EmpresaResultado
from application.ports.repositories import Relogio, RepositorioEmpresa
from domain.exceptions.empresa import EmpresaNaoEncontrada


class AtualizarEmpresaUseCase:
    """Atualiza os dados cadastrais de uma empresa existente."""

    def __init__(self, repositorio: RepositorioEmpresa, relogio: Relogio) -> None:
        self._repositorio = repositorio
        self._relogio = relogio

    async def execute(self, comando: AtualizarEmpresaComando) -> EmpresaResultado:
        """Aplica as alteracoes informadas e devolve a empresa atualizada."""
        empresa = await self._repositorio.obter_por_cnpj(comando.cnpj)
        if empresa is None:
            raise EmpresaNaoEncontrada(str(comando.cnpj))

        atualizada = empresa.com_dados_atualizados(
            razao_social=comando.razao_social,
            nome_fantasia=comando.nome_fantasia,
            inscricao_estadual=comando.inscricao_estadual,
            uf=comando.uf,
            municipio=comando.municipio,
            regime_tributario=comando.regime_tributario,
            situacao=comando.situacao,
            contador_responsavel=comando.contador_responsavel,
            data_abertura=comando.data_abertura,
            atualizada_em=self._relogio.agora(),
        )

        await self._repositorio.salvar(atualizada)
        return EmpresaResultado.de_entidade(atualizada)
