"""Modelo ORM do registro 0000 (identificacao do arquivo SPED).

Tabela `empresa_0000` - 1 linha por (cnpj, competencia).

O registro 0000 identifica a empresa e a competencia do arquivo SPED.
Em caso de reprocessamento, atualizamos os campos (a competencia e o CNPJ
nao mudam para o mesmo arquivo - mas o arquivo pode cobrir outra
competencia, gerando uma nova linha).
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.persistence.models.base import Base


class Empresa0000Model(Base):
    """Persistencia do registro 0000 (cabecalho do arquivo SPED)."""

    __tablename__ = "empresa_0000"

    # Chave primaria natural: (cnpj, competencia).
    cnpj: Mapped[str] = mapped_column(String(14), primary_key=True)
    competencia: Mapped[str] = mapped_column(String(7), primary_key=True)

    # Campos do registro 0000.
    cnpj_arquivo: Mapped[str] = mapped_column(String(14), nullable=False)
    ie: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    dt_ini: Mapped[date] = mapped_column(Date, nullable=False)
    dt_fim: Mapped[date] = mapped_column(Date, nullable=False)
    cod_fin: Mapped[str] = mapped_column(String(1), nullable=False)
    uf: Mapped[str] = mapped_column(String(2), nullable=False)

    # Metadados de processamento.
    processado_em: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    linha_arquivo: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


__all__ = ["Empresa0000Model"]
