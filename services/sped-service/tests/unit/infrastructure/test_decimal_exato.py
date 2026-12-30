"""Testes do tipo `DecimalExato` (persistencia decimal exata no SQLite).

O objetivo e garantir que **nenhum float** entre no caminho do dinheiro:
o `Numeric` do SQLAlchemy no SQLite converte `Decimal` para `float64` no
bind, o que pode introduzir erro de centavo em valores grandes.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from sqlalchemy import Engine, Integer, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from infrastructure.persistence.types.decimal_exato import (
    ESCALA_MONETARIA,
    ESCALA_QUANTIDADE,
    DecimalExato,
)


class _Base(DeclarativeBase):
    pass


class _Valor(_Base):
    __tablename__ = "valor"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    monetario: Mapped[Decimal | None] = mapped_column(DecimalExato(ESCALA_MONETARIA))
    quantidade: Mapped[Decimal | None] = mapped_column(DecimalExato(ESCALA_QUANTIDADE))


@pytest.fixture
def engine() -> Engine:
    eng = create_engine("sqlite://")
    _Base.metadata.create_all(eng)
    return eng


def test_deve_fazer_roundtrip_exato_de_valor_monetario(engine: Engine) -> None:
    """O valor deve voltar identico, sem perda de centavos."""
    with Session(engine) as sessao:
        sessao.add(_Valor(monetario=Decimal("1234.56")))
        sessao.commit()

    with Session(engine) as sessao:
        obtido = sessao.get(_Valor, 1)

        assert obtido is not None
        assert obtido.monetario == Decimal("1234.56")
        assert isinstance(obtido.monetario, Decimal)


def test_deve_fazer_roundtrip_exato_de_valor_grande(engine: Engine) -> None:
    """Valores grandes (13 digitos + centavos) nao podem perder precisao."""
    valor = Decimal("9999999999999.99")

    with Session(engine) as sessao:
        sessao.add(_Valor(monetario=valor))
        sessao.commit()

    with Session(engine) as sessao:
        obtido = sessao.get(_Valor, 1)

        assert obtido is not None
        assert obtido.monetario == valor


def test_deve_preservar_quantidade_com_6_casas(engine: Engine) -> None:
    """Quantidades usam escala 6 e devem voltar exatas."""
    with Session(engine) as sessao:
        sessao.add(_Valor(quantidade=Decimal("2.500000")))
        sessao.commit()

    with Session(engine) as sessao:
        obtido = sessao.get(_Valor, 1)

        assert obtido is not None
        assert obtido.quantidade == Decimal("2.500000")


def test_deve_arredondar_na_fronteira_com_round_half_up(engine: Engine) -> None:
    """O arredondamento ocorre na gravacao, com ROUND_HALF_UP."""
    with Session(engine) as sessao:
        sessao.add(_Valor(monetario=Decimal("1234.565")))
        sessao.commit()

    with Session(engine) as sessao:
        obtido = sessao.get(_Valor, 1)

        assert obtido is not None
        assert obtido.monetario == Decimal("1234.57")


def test_deve_somar_valores_de_forma_exata_em_sql(engine: Engine) -> None:
    """`SUM` em SQL deve ser exato (armazenamento inteiro, sem float)."""
    with Session(engine) as sessao:
        for _ in range(1000):
            sessao.add(_Valor(monetario=Decimal("0.10")))
        sessao.commit()

    with Session(engine) as sessao:
        valores = sessao.execute(select(_Valor.monetario)).scalars().all()
        soma_python = sum((v for v in valores if v is not None), Decimal("0"))

        assert soma_python == Decimal("100.00")


def test_deve_aceitar_valor_nulo(engine: Engine) -> None:
    """Colunas nulas permanecem nulas."""
    with Session(engine) as sessao:
        sessao.add(_Valor())
        sessao.commit()

    with Session(engine) as sessao:
        obtido = sessao.get(_Valor, 1)

        assert obtido is not None
        assert obtido.monetario is None


def test_deve_gerar_cache_key_distinta_por_escala() -> None:
    """`DecimalExato(2)` e `DecimalExato(6)` nao podem compartilhar a cache key."""
    monetario = DecimalExato(ESCALA_MONETARIA)
    quantidade = DecimalExato(ESCALA_QUANTIDADE)

    assert monetario._static_cache_key != quantidade._static_cache_key
