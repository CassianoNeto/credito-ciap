"""Caso de uso: cadastrar uma empresa na carteira."""

from __future__ import annotations

from application.dto.empresa_dto import CadastrarEmpresaComando, EmpresaResultado
from application.ports.repositories import GeradorId, Relogio, RepositorioEmpresa
from domain.entities.empresa import Empresa
from domain.exceptions.empresa import EmpresaJaCadastrada


class CadastrarEmpresaUseCase:
    """Cadastra uma empresa, rejeitando CNPJ ja existente.

    Dependencias recebidas pelo construtor: o caso de uso nao conhece
    implementacoes concretas nem frameworks.
    """

    def __init__(
        self,
        repositorio: RepositorioEmpresa,
        relogio: Relogio,
        gerador_id: GeradorId,
    ) -> None:
        self._repositorio = repositorio
        self._relogio = relogio
        self._gerador_id = gerador_id

    async def execute(self, comando: CadastrarEmpresaComando) -> EmpresaResultado:
        """Cadastra a empresa e devolve o resultado."""
        if await self._repositorio.obter_por_cnpj(comando.cnpj) is not None:
            raise EmpresaJaCadastrada(str(comando.cnpj))

        hoje = self._relogio.agora()
        empresa = Empresa(
            id=self._gerador_id.novo(),
            cnpj=comando.cnpj,
            razao_social=comando.razao_social,
            nome_fantasia=comando.nome_fantasia,
            inscricao_estadual=comando.inscricao_estadual,
            uf=comando.uf,
            municipio=comando.municipio,
            regime_tributario=comando.regime_tributario,
            situacao=comando.situacao,
            contador_responsavel=comando.contador_responsavel,
            data_abertura=comando.data_abertura,
            criada_em=hoje,
            atualizada_em=hoje,
        )

        await self._repositorio.salvar(empresa)
        return EmpresaResultado.de_entidade(empresa)
