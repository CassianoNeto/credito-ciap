"""Value object do indice de participacao do bem no CIAP.

O coeficiente de participacao e a fracao do ICMS do bem que efetivamente
participa do credito (regra 02): `vl_icms_bem / vl_total_bem`.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from domain.exceptions.credito import IndiceParticipacaoInvalido

SEIS_CASAS = Decimal("0.000001")


@dataclass(frozen=True, slots=True)
class IndiceParticipacao:
    """Fracao do ICMS do bem passiveis de apropriacao, no intervalo 0..1.

    Zero significa bem integralizado (nao gera credito); um significa
    participacao integral.
    """

    valor: Decimal

    def __post_init__(self) -> None:
        if self.valor < 0 or self.valor > 1:
            raise IndiceParticipacaoInvalido(f"valor deve estar em 0..1, recebido {self.valor}")
        object.__setattr__(self, "valor", self.valor.quantize(SEIS_CASAS, rounding=ROUND_HALF_UP))

    @classmethod
    def calcular(cls, valor_icms: Decimal, valor_total: Decimal) -> IndiceParticipacao:
        """Indice = `vl_icms_bem / vl_total_bem`.

        Divisao por zero e erro explicito: um bem sem valor total nao tem
        indice, e o projeto proibe assumir 0 silencioso.
        """
        if valor_total <= 0:
            raise IndiceParticipacaoInvalido(
                f"valor total do bem deve ser positivo, recebido {valor_total}"
            )
        if valor_icms < 0:
            raise IndiceParticipacaoInvalido(
                f"ICMS do bem nao pode ser negativo, recebido {valor_icms}"
            )
        return cls(valor=valor_icms / valor_total)

    @property
    def eh_zero(self) -> bool:
        """Bem integralizado: nao ha credito a apropriar."""
        return self.valor == 0

    @property
    def eh_total(self) -> bool:
        """Participacao integral: todo o ICMS do bem gera credito."""
        return self.valor == 1
