"""Testes unitarios do caso de uso de cadastro de empresa.

Usam dublês em memoria das ports: sem banco e sem rede.
"""

from __future__ import annotations

from datetime import date

import pytest

from application.dto.empresa_dto import CadastrarEmpresaComando
from application.use_cases.cadastrar_empresa import CadastrarEmpresaUseCase
from domain.entities.empresa import Empresa
from domain.entities.regime_vigencia import RegimeTributario
from domain.exceptions.empresa import EmpresaJaCadastrada
from domain.value_objects.cnpj import CNPJ
from tests.factories.cnpj_factory import cnpj_valido

CNPJ_EXEMPLO = cnpj_valido("123456780001")


class RepositorioEmpresaEmMemoria:
    """Duble do port `RepositorioEmpresa` para testes unitarios."""

    def __init__(self, empresas: list[Empresa] | None = None) -> None:
        self.empresas = list(empresas or [])

    async def obter_por_cnpj(self, cnpj: CNPJ) -> Empresa | None:
        return next((empresa for empresa in self.empresas if str(empresa.cnpj) == str(cnpj)), None)

    async def obter_por_id(self, empresa_id: str) -> Empresa | None:
        return next((empresa for empresa in self.empresas if empresa.id == empresa_id), None)

    async def salvar(self, empresa: Empresa) -> None:
        self.empresas = [existente for existente in self.empresas if existente.id != empresa.id] + [
            empresa
        ]

    async def listar(self, **_filtros: object) -> tuple[list[Empresa], int]:
        return list(self.empresas), len(self.empresas)


class RelogioFixo:
    """Duble do port `Relogio` com data deterministica."""

    def __init__(self, data: date) -> None:
        self._data = data

    def agora(self) -> date:
        return self._data


class GeradorIdSequencial:
    """Duble do port `GeradorId` com ids previsiveis."""

    def __init__(self) -> None:
        self._contador = 0

    def novo(self) -> str:
        self._contador += 1
        return f"id-{self._contador:04d}"


@pytest.fixture
def comando() -> CadastrarEmpresaComando:
    return CadastrarEmpresaComando(
        cnpj=CNPJ(CNPJ_EXEMPLO),
        razao_social="Industria Exemplo LTDA",
        uf="SP",
        municipio="Sao Paulo",
        regime_tributario=RegimeTributario.REAL,
        contador_responsavel="Maria Contadora",
    )


async def test_deve_cadastrar_empresa_e_devolver_o_resultado(
    comando: CadastrarEmpresaComando,
) -> None:
    repositorio = RepositorioEmpresaEmMemoria()
    caso_de_uso = CadastrarEmpresaUseCase(
        repositorio, RelogioFixo(date(2026, 12, 29)), GeradorIdSequencial()
    )

    resultado = await caso_de_uso.execute(comando)

    assert resultado.cnpj == CNPJ_EXEMPLO
    assert resultado.razao_social == "Industria Exemplo LTDA"
    assert resultado.regime_tributario is RegimeTributario.REAL
    assert resultado.criada_em == date(2026, 12, 29)


async def test_deve_rejeitar_cnpj_ja_cadastrado(comando: CadastrarEmpresaComando) -> None:
    repositorio = RepositorioEmpresaEmMemoria()
    caso_de_uso = CadastrarEmpresaUseCase(
        repositorio, RelogioFixo(date(2026, 12, 29)), GeradorIdSequencial()
    )
    await caso_de_uso.execute(comando)

    with pytest.raises(EmpresaJaCadastrada):
        await caso_de_uso.execute(comando)


async def test_deve_persistir_a_empresa_no_repositorio(
    comando: CadastrarEmpresaComando,
) -> None:
    repositorio = RepositorioEmpresaEmMemoria()
    caso_de_uso = CadastrarEmpresaUseCase(
        repositorio, RelogioFixo(date(2026, 12, 29)), GeradorIdSequencial()
    )

    await caso_de_uso.execute(comando)

    assert len(repositorio.empresas) == 1
    assert repositorio.empresas[0].cnpj == CNPJ(CNPJ_EXEMPLO)
