"""Modelo ORM do arquivo ingerido (tabela `arquivos`).

Schema alinhado com `.opencode/rules/04-dados-processamento.md`, com
adapcao para o servico de ingestao (sem FK cross-service para
`companies.empresas` - o CNPJ e validado via HTTP).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from infrastructure.persistence.models.base import Base


class ArquivoModel(Base):
    """Persistencia da entidade de dominio `Arquivo`."""

    __tablename__ = "arquivos"
    __table_args__ = (
        UniqueConstraint(
            "cnpj",
            "competencia",
            "tipo",
            "sha256",
            name="uq_arquivos_idempotencia",
        ),
        Index("idx_arquivos_cnpj_competencia", "cnpj", "competencia"),
        Index("idx_arquivos_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    cnpj: Mapped[str] = mapped_column(String(14), nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    competencia: Mapped[str] = mapped_column(String(7), nullable=False)  # "AAAA-MM"
    nome_original: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    tamanho_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    tentativas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    erro_texto: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    processado_em: Mapped[datetime | None] = mapped_column(DateTime)
