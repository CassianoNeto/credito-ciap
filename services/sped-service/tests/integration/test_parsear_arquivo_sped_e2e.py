"""Teste end-to-end do sped-service: parse + persistencia em SQLite real.

Valida a cadeia completa: bytes do arquivo SPED -> parser -> contexto
posicional (0305/C170) -> lote -> upsert em `sped-{cnpj}.sqlite`.
"""

from __future__ import annotations

from decimal import Decimal
from io import BytesIO

import pytest

from application.dto.sped_dto import ParsearArquivoSpedComando
from application.use_cases.parsear_arquivo_sped import ParsearArquivoSpedUseCase
from infrastructure.persistence.repositories.sqlalchemy_registros_sped_repository import (
    SqlAlchemyRegistrosSpedRepository,
)
from tests.conftest import CNPJ_TESTE, COMPETENCIA_TESTE
from tests.unit.application.fakes import GeradorIdSequencial, RelogioFixo

CHAVE_VALIDA = "35240112345678000195550010000001231000000127"

ARQUIVO_SPED = "\r\n".join(
    [
        f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|",
        "|0300|BEM001|NOBREAK APC 3000VA|03|85044090||1850.00|",
        "|0305|COMP001|2.500000|",
        "|G110|10000.00|1800.00|01|01|",
        "|G125|BEM001|20260315|IM|333.00|0|0|0|001|333.00|",
        "|G125|BEM001|20260320|BA|0|0|0|0||",
        f"|G130|{CHAVE_VALIDA}|BEM001|",
        (
            "|C100|0|0|FORN001|55|00|1|12345|"
            f"{CHAVE_VALIDA}|20260310|20260310|1850.00|0|0|0|1850.00|"
        ),
        "|C170|1|PROD001|85044090|1551|1.000|1850.00|333.00|",
        "|C170|2|PROD002|85044090|1551|2.000|3700.00|666.00|",
    ]
)


def _arquivo() -> BytesIO:
    return BytesIO((ARQUIVO_SPED + "\r\n").encode("ascii"))


@pytest.mark.asyncio
async def test_deve_processar_e_persistir_arquivo_sped_completo(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """O pipeline completo deve persistir todos os registros do arquivo."""
    # Arrange
    caso = ParsearArquivoSpedUseCase(
        repositorio=repositorio_sped,
        relogio=RelogioFixo(),
        gerador_id=GeradorIdSequencial(),
    )

    # Act
    resultado = await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA_TESTE,
            arquivo_bytes=_arquivo(),
        )
    )

    # Assert
    assert resultado.erros == []
    assert resultado.itens_total == 10
    assert resultado.itens_processados == 10

    bens = await repositorio_sped.listar_bens(CNPJ_TESTE, COMPETENCIA_TESTE)
    assert len(bens) == 1
    assert bens[0].cod_ind_bem == "BEM001"

    movimentos = await repositorio_sped.listar_movimentos(CNPJ_TESTE, COMPETENCIA_TESTE)
    assert len(movimentos) == 2
    assert [m.tipo_mov for m in movimentos] == ["IM", "BA"]

    saldos = await repositorio_sped.listar_saldos_ciap(CNPJ_TESTE, COMPETENCIA_TESTE)
    assert len(saldos) == 1
    assert saldos[0].vl_icms == "1800.00"


@pytest.mark.asyncio
async def test_deve_vincular_item_c170_a_nota_c100(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """O C170 deve ser gravado com a chave do C100 que o precede."""
    # Arrange
    caso = ParsearArquivoSpedUseCase(
        repositorio=repositorio_sped,
        relogio=RelogioFixo(),
        gerador_id=GeradorIdSequencial(),
    )

    # Act
    await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA_TESTE,
            arquivo_bytes=_arquivo(),
        )
    )

    # Assert
    from sqlalchemy import select

    from infrastructure.persistence.models import NotaEntradaItemModel
    from infrastructure.persistence.session import criar_session_factory

    engine = await repositorio_sped._armazenamento.cache.obter(CNPJ_TESTE)
    fabrica = criar_session_factory(engine)
    async with fabrica() as sessao:
        modelos = (await sessao.execute(select(NotaEntradaItemModel))).scalars().all()

        assert len(modelos) == 2
        assert {m.chave_nfe for m in modelos} == {CHAVE_VALIDA}
        assert {m.num_item for m in modelos} == {1, 2}


@pytest.mark.asyncio
async def test_deve_vincular_componente_0305_ao_bem_pai_0300(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """O 0305 deve ser gravado com o codigo do bem pai (0300)."""
    # Arrange
    caso = ParsearArquivoSpedUseCase(
        repositorio=repositorio_sped,
        relogio=RelogioFixo(),
        gerador_id=GeradorIdSequencial(),
    )

    # Act
    await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA_TESTE,
            arquivo_bytes=_arquivo(),
        )
    )

    # Assert
    from sqlalchemy import select

    from infrastructure.persistence.models import BemComponenteModel
    from infrastructure.persistence.session import criar_session_factory

    engine = await repositorio_sped._armazenamento.cache.obter(CNPJ_TESTE)
    fabrica = criar_session_factory(engine)
    async with fabrica() as sessao:
        modelos = (await sessao.execute(select(BemComponenteModel))).scalars().all()

        assert len(modelos) == 1
        assert modelos[0].cod_item == "BEM001"
        assert modelos[0].cod_item_comp == "COMP001"
        assert modelos[0].qt_comp == Decimal("2.500000")


@pytest.mark.asyncio
async def test_deve_registrar_erro_quando_componente_sem_bem_pai(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """0305 sem 0300 anterior deve gerar erro nao-abortivo, sem gravar."""
    # Arrange
    caso = ParsearArquivoSpedUseCase(
        repositorio=repositorio_sped,
        relogio=RelogioFixo(),
        gerador_id=GeradorIdSequencial(),
    )
    conteudo = "\r\n".join(
        [
            f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|",
            "|0305|COMP001|2.500000|",
        ]
    )

    # Act
    resultado = await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA_TESTE,
            arquivo_bytes=BytesIO((conteudo + "\r\n").encode("ascii")),
        )
    )

    # Assert
    assert len(resultado.erros) == 1
    assert resultado.erros[0].codigo == "BEM_PAI_NAO_ENCONTRADO"
    assert resultado.itens_total == 2  # o parse continua


@pytest.mark.asyncio
async def test_deve_registrar_erro_quando_item_sem_nota(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """C170 sem C100 anterior deve gerar erro nao-abortivo, sem gravar."""
    # Arrange
    caso = ParsearArquivoSpedUseCase(
        repositorio=repositorio_sped,
        relogio=RelogioFixo(),
        gerador_id=GeradorIdSequencial(),
    )
    conteudo = "\r\n".join(
        [
            f"|0000|{CNPJ_TESTE}|ISENTO|20260301|20260331|1|SP|",
            "|C170|1|PROD001|85044090|1551|1.000|1850.00|333.00|",
        ]
    )

    # Act
    resultado = await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA_TESTE,
            arquivo_bytes=BytesIO((conteudo + "\r\n").encode("ascii")),
        )
    )

    # Assert
    assert len(resultado.erros) == 1
    assert resultado.erros[0].codigo == "NOTA_NAO_ENCONTRADA"


@pytest.mark.asyncio
async def test_deve_reprocessar_sem_duplicar_registros(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """Processar o mesmo arquivo duas vezes nao pode duplicar registros."""
    # Arrange
    caso = ParsearArquivoSpedUseCase(
        repositorio=repositorio_sped,
        relogio=RelogioFixo(),
        gerador_id=GeradorIdSequencial(),
    )

    # Act
    await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA_TESTE,
            arquivo_bytes=_arquivo(),
        )
    )
    await caso.execute(
        ParsearArquivoSpedComando(
            cnpj=CNPJ_TESTE,
            competencia=COMPETENCIA_TESTE,
            arquivo_bytes=_arquivo(),
        )
    )

    # Assert - bens e notas tem chave natural (upsert); movimentos nao.
    bens = await repositorio_sped.listar_bens(CNPJ_TESTE, COMPETENCIA_TESTE)
    assert len(bens) == 1

    from sqlalchemy import func, select

    from infrastructure.persistence.models import NotaEntradaItemModel
    from infrastructure.persistence.session import criar_session_factory

    engine = await repositorio_sped._armazenamento.cache.obter(CNPJ_TESTE)
    fabrica = criar_session_factory(engine)
    async with fabrica() as sessao:
        total = await sessao.execute(select(func.count()).select_from(NotaEntradaItemModel))
        assert total.scalar_one() == 2  # 2 itens, nao 4
