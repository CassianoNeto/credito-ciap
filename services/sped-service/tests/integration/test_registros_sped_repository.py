"""Testes de integracao do repositorio de registros SPED (SQLite real).

Cada CNPJ tem seu proprio arquivo `sped-{cnpj}.sqlite`. Os testes
verificam: persistencia, idempotencia (upsert), isolamento entre CNPJs,
precisao decimal exata e limpeza de competencia.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from contracts.sped.registros import (
    MovimentoCIAP,
    Registro0000,
    Registro0300,
    RegistroC100,
    RegistroG110,
    RegistroG125,
    RegistroG130,
)

from application.dto.sped_dto import (
    ComponenteBemPendente,
    ItemNotaPendente,
    LotePersistenciaSped,
)
from infrastructure.adapters.sqlite_armazenamento_sped import SqliteArmazenamentoSped
from infrastructure.persistence.repositories.sqlalchemy_registros_sped_repository import (
    SqlAlchemyRegistrosSpedRepository,
)
from tests.conftest import CNPJ_TESTE, COMPETENCIA_TESTE

CHAVE_VALIDA = "35240112345678000195550010000001231000000127"
OUTRO_CNPJ = "98765432000188"


def _lote_completo() -> LotePersistenciaSped:
    """Monta um lote com um registro de cada tipo."""
    lote = LotePersistenciaSped()
    lote.registros_0000.append(
        Registro0000(
            cnpj=CNPJ_TESTE,
            ie="123456789",
            dt_ini=date(2026, 3, 1),
            dt_fim=date(2026, 3, 31),
            cod_fin="1",
            uf="SP",
        )
    )
    lote.bens_cadastro.append(
        Registro0300(
            cod_item="BEM001",
            descr_item="NOBREAK APC 3000VA",
            tip_item="03",
            ncm="85044090",
            class_item="1234",
            vl_item=Decimal("1850.00"),
        )
    )
    lote.bens_componentes.append(
        ComponenteBemPendente(
            cod_item="BEM001",
            cod_item_comp="COMP001",
            qt_comp=Decimal("2.500000"),
        )
    )
    lote.ciap_saldos.append(
        RegistroG110(
            vl_bc_tot=Decimal("10000.00"),
            vl_icms=Decimal("1800.00"),
            cod_pis="01",
            cod_cofins="01",
        )
    )
    lote.bens_movimentos.append(
        RegistroG125(
            cod_ind_bem="BEM001",
            dt_mov=date(2026, 3, 15),
            tipo_mov=MovimentoCIAP.IM,
            vl_imob_icms_op=Decimal("333.00"),
            vl_imob_icms_st=Decimal("11.00"),
            vl_imob_icms_frt=Decimal("22.00"),
            vl_imob_icms_dif=Decimal("33.00"),
            num_parc=1,
            vl_parc_pass=Decimal("333.00"),
        )
    )
    lote.vinculos_bem_nfe.append(RegistroG130(chave_nfe=CHAVE_VALIDA, cod_item="BEM001"))
    lote.notas_entrada.append(
        RegistroC100(
            ind_oper="0",
            ind_emit="0",
            cod_part="FORN001",
            cod_mod="55",
            cod_sit="00",
            ser="1",
            num_doc="12345",
            chave_nfe=CHAVE_VALIDA,
            dt_doc=date(2026, 3, 10),
            dt_e_s=date(2026, 3, 10),
            vl_doc=Decimal("1850.00"),
            ind_pgto="0",
            vl_desc=Decimal("0"),
            vl_abat_nt=Decimal("0"),
            vl_merc=Decimal("1850.00"),
        )
    )
    lote.notas_entrada_itens.append(
        ItemNotaPendente(
            chave_nfe=CHAVE_VALIDA,
            num_item=1,
            cod_prod="PROD001",
            ncm="85044090",
            cfop="1551",
            qtd=Decimal("1.000000"),
            vl_item=Decimal("1850.00"),
            vl_icms=Decimal("333.00"),
        )
    )
    return lote


@pytest.mark.asyncio
async def test_deve_persistir_todos_os_tipos_de_registro(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """O flush deve gravar todos os 8 tipos de registro do lote."""
    # Arrange
    lote = _lote_completo()

    # Act
    total = await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, lote)

    # Assert
    assert total == 8
    bens = await repositorio_sped.listar_bens(CNPJ_TESTE, COMPETENCIA_TESTE)
    assert len(bens) == 1
    assert bens[0].cod_ind_bem == "BEM001"
    assert bens[0].vl_item == "1850.00"

    movimentos = await repositorio_sped.listar_movimentos(CNPJ_TESTE, COMPETENCIA_TESTE)
    assert len(movimentos) == 1
    assert movimentos[0].tipo_mov == "IM"
    assert movimentos[0].vl_imob_icms_op == "333.00"

    saldos = await repositorio_sped.listar_saldos_ciap(CNPJ_TESTE, COMPETENCIA_TESTE)
    assert len(saldos) == 1
    assert saldos[0].vl_icms == "1800.00"
    assert saldos[0].cod_pis == "01"


@pytest.mark.asyncio
async def test_deve_criar_arquivo_sqlite_por_cnpj(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
    armazenamento_sped: SqliteArmazenamentoSped,
) -> None:
    """Cada CNPJ deve ter seu proprio arquivo `sped-{cnpj}.sqlite`."""
    # Act
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, _lote_completo())

    # Assert
    caminho = armazenamento_sped.caminho_arquivo(CNPJ_TESTE)
    assert caminho.endswith(f"sped-{CNPJ_TESTE}.sqlite")


@pytest.mark.asyncio
async def test_deve_isolar_dados_entre_cnpjs(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """Dados de um CNPJ nao podem aparecer na consulta de outro."""
    # Arrange
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, _lote_completo())

    # Act
    bens_outro = await repositorio_sped.listar_bens(OUTRO_CNPJ, COMPETENCIA_TESTE)
    movs_outro = await repositorio_sped.listar_movimentos(OUTRO_CNPJ, COMPETENCIA_TESTE)

    # Assert
    assert bens_outro == ()
    assert movs_outro == ()


@pytest.mark.asyncio
async def test_deve_fazer_upsert_sem_duplicar_bens_ao_reprocessar(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """Reprocessar o mesmo arquivo nao pode duplicar o cadastro do bem."""
    # Arrange
    lote = _lote_completo()

    # Act
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, lote)
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, lote)

    # Assert
    bens = await repositorio_sped.listar_bens(CNPJ_TESTE, COMPETENCIA_TESTE)
    assert len(bens) == 1


@pytest.mark.asyncio
async def test_deve_atualizar_valor_do_bem_no_reprocessamento(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """No reprocessamento, o upsert deve atualizar o valor do bem."""
    # Arrange
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, _lote_completo())
    lote_novo = _lote_completo()
    lote_novo.bens_cadastro[0] = Registro0300(
        cod_item="BEM001",
        descr_item="NOBREAK APC 3000VA",
        tip_item="03",
        ncm="85044090",
        class_item="1234",
        vl_item=Decimal("1999.99"),
    )

    # Act
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, lote_novo)

    # Assert
    bens = await repositorio_sped.listar_bens(CNPJ_TESTE, COMPETENCIA_TESTE)
    assert len(bens) == 1
    assert bens[0].vl_item == "1999.99"


@pytest.mark.asyncio
async def test_deve_preservar_precisao_decimal_exata(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """Valores monetarios devem ser persistidos sem perda de precisao."""
    # Arrange
    lote = LotePersistenciaSped()
    lote.ciap_saldos.append(
        RegistroG110(
            vl_bc_tot=Decimal("9999999999999.99"),
            vl_icms=Decimal("123456789.12"),
            cod_pis="01",
            cod_cofins="01",
        )
    )

    # Act
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, lote)

    # Assert
    saldos = await repositorio_sped.listar_saldos_ciap(CNPJ_TESTE, COMPETENCIA_TESTE)
    assert saldos[0].vl_bc_tot == "9999999999999.99"
    assert saldos[0].vl_icms == "123456789.12"


@pytest.mark.asyncio
async def test_deve_limpar_competencia_sem_apagar_catalogo_de_bens(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """`limpar_competencia` apaga a competencia, mas preserva o catalogo de bens."""
    # Arrange
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, _lote_completo())

    # Act
    removidos = await repositorio_sped.limpar_competencia(CNPJ_TESTE, COMPETENCIA_TESTE)

    # Assert
    assert removidos == 5  # 1 saldo + 1 movimento + 1 vinculo + 1 nota + 1 item
    assert await repositorio_sped.listar_saldos_ciap(CNPJ_TESTE, COMPETENCIA_TESTE) == ()
    assert await repositorio_sped.listar_movimentos(CNPJ_TESTE, COMPETENCIA_TESTE) == ()
    bens = await repositorio_sped.listar_bens(CNPJ_TESTE, COMPETENCIA_TESTE)
    assert len(bens) == 1  # catalogo preservado


@pytest.mark.asyncio
async def test_deve_nao_duplicar_itens_de_nota_no_reprocessamento(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """O item C170 (nota_entrada_item) tem chave natural - o upsert nao duplica."""
    # Arrange
    lote = _lote_completo()

    # Act
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, lote)
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, lote)

    # Assert - consulta direta na tabela (o port nao expoe os itens).
    from sqlalchemy import func, select

    from infrastructure.persistence.models import NotaEntradaItemModel
    from infrastructure.persistence.session import criar_session_factory

    engine = await repositorio_sped._armazenamento.cache.obter(CNPJ_TESTE)
    fabrica = criar_session_factory(engine)
    async with fabrica() as sessao:
        total = await sessao.execute(select(func.count()).select_from(NotaEntradaItemModel))
        assert total.scalar_one() == 1


@pytest.mark.asyncio
async def test_deve_gravar_nota_com_cod_sit_05_usando_chave_sintetica(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """C100 sem CHV_NFE (COD_SIT=05) deve ser gravado com chave sintetica."""
    # Arrange
    lote = LotePersistenciaSped()
    lote.notas_entrada.append(
        RegistroC100(
            ind_oper="0",
            ind_emit="0",
            cod_part="FORN002",
            cod_mod="55",
            cod_sit="05",
            ser="1",
            num_doc="12346",
            chave_nfe="",
            dt_doc=date(2026, 3, 10),
            dt_e_s=None,
            vl_doc=Decimal("100.00"),
            ind_pgto="0",
        )
    )

    # Act
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, lote)

    # Assert
    from sqlalchemy import select

    from infrastructure.persistence.models import NotaEntradaModel
    from infrastructure.persistence.session import criar_session_factory

    engine = await repositorio_sped._armazenamento.cache.obter(CNPJ_TESTE)
    fabrica = criar_session_factory(engine)
    async with fabrica() as sessao:
        modelos = (await sessao.execute(select(NotaEntradaModel))).scalars().all()
        assert len(modelos) == 1
        assert modelos[0].chave_nfe.startswith("SYNTH-")
        assert modelos[0].cod_sit == "05"
        assert modelos[0].vl_doc == Decimal("100.00")


@pytest.mark.asyncio
async def test_deve_gerar_chave_sintetica_deterministica(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """A mesma nota sem chave deve gerar sempre a mesma chave sintetica."""
    # Arrange
    lote = LotePersistenciaSped()
    lote.notas_entrada.append(
        RegistroC100(
            ind_oper="0",
            ind_emit="0",
            cod_part="FORN002",
            cod_mod="55",
            cod_sit="05",
            ser="1",
            num_doc="12346",
            chave_nfe="",
            dt_doc=date(2026, 3, 10),
            dt_e_s=None,
            vl_doc=Decimal("100.00"),
            ind_pgto="0",
        )
    )

    # Act
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, lote)
    await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, lote)

    # Assert
    from sqlalchemy import func, select

    from infrastructure.persistence.models import NotaEntradaModel
    from infrastructure.persistence.session import criar_session_factory

    engine = await repositorio_sped._armazenamento.cache.obter(CNPJ_TESTE)
    fabrica = criar_session_factory(engine)
    async with fabrica() as sessao:
        total = await sessao.execute(select(func.count()).select_from(NotaEntradaModel))
        assert total.scalar_one() == 1


@pytest.mark.asyncio
async def test_deve_devolver_zero_quando_lote_vazio(
    repositorio_sped: SqlAlchemyRegistrosSpedRepository,
) -> None:
    """Lote vazio nao deve gravar nem criar tabelas."""
    # Act
    total = await repositorio_sped.flush(CNPJ_TESTE, COMPETENCIA_TESTE, LotePersistenciaSped())

    # Assert
    assert total == 0
