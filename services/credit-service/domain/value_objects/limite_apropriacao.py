"""Value object do limite de apropriacao do credito de ICMS sobre imobilizado.

O regime Presumido tem apropriacao limitada (art. 26, §3º, III, Lei
9.249/1995). O limite e um **parametro tributario versionado**: vale para
uma UF, um regime e uma vigencia, e nunca e constante no codigo (regra 02).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from contracts.common.tipos import RegimeTributario


@dataclass(frozen=True, slots=True)
class LimiteApropriacao:
    """Limite de apropriacao vigente para uma UF e um regime.

    `vigencia_fim` nulo significa "vigente ate ser revogado".
    `fundamento_legal` e obrigatorio: sem ele o parametro nao entra em
    producao (regra 02).
    """

    uf: str
    regime: RegimeTributario
    valor: Decimal
    vigencia_inicio: date
    vigencia_fim: date | None
    meses_apropriacao: int
    fundamento_legal: str

    def __post_init__(self) -> None:
        if self.vigencia_fim is not None and self.vigencia_fim < self.vigencia_inicio:
            raise ValueError(
                f"vigencia final ({self.vigencia_fim}) anterior a inicial ({self.vigencia_inicio})"
            )
        if self.meses_apropriacao < 1:
            raise ValueError(
                f"meses de apropriacao deve ser >= 1, recebido {self.meses_apropriacao}"
            )
        if not self.fundamento_legal.strip():
            raise ValueError("parametro tributario exige fundamento legal")

    def vigente_em(self, data: date) -> bool:
        """Verdadeiro quando o parametro esta vigente na data informada."""
        if data < self.vigencia_inicio:
            return False
        return self.vigencia_fim is None or data <= self.vigencia_fim
