"""Value object de competencia mensal (AAAA-MM).

A competencia e a unidade de tempo do CIAP: todo o rateio 1/48, todo o
saldo e toda a conciliação com o G110 são por competencia.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from domain.exceptions.credito import CompetenciaInvalida

_ANO_MINIMO = 2000
_ANO_MAXIMO = 2100


@dataclass(frozen=True, slots=True)
class Competencia:
    """Competencia mensal, sempre representa pelo primeiro dia do mes.

    Invariantes: ano em 2000..2100 e mes em 1..12.
    """

    ano: int
    mes: int

    def __post_init__(self) -> None:
        if not _ANO_MINIMO <= self.ano <= _ANO_MAXIMO:
            raise CompetenciaInvalida(
                f"ano deve estar em {_ANO_MINIMO}..{_ANO_MAXIMO}, recebido {self.ano}"
            )
        if not 1 <= self.mes <= 12:
            raise CompetenciaInvalida(f"mes deve estar em 1..12, recebido {self.mes}")

    @classmethod
    def de_texto(cls, texto: str) -> Competencia:
        """Constroi a competencia a partir do formato canonico 'AAAA-MM'."""
        partes = texto.split("-")
        if len(partes) != 2:
            raise CompetenciaInvalida(f"{texto!r} nao esta no formato AAAA-MM")
        try:
            return cls(ano=int(partes[0]), mes=int(partes[1]))
        except ValueError as exc:
            raise CompetenciaInvalida(f"{texto!r} nao e uma competencia valida") from exc

    @classmethod
    def de_data(cls, data: date) -> Competencia:
        """Competencia que contem a data informada."""
        return cls(ano=data.year, mes=data.month)

    @property
    def data(self) -> date:
        """Primeiro dia do mes da competencia."""
        return date(self.ano, self.mes, 1)

    def mais_meses(self, meses: int) -> Competencia:
        """Competencia deslocada em `meses` meses (aceita valor negativo)."""
        total = self.ano * 12 + (self.mes - 1) + meses
        ano, mes = divmod(total, 12)
        return Competencia(ano=ano, mes=mes + 1)

    def anterior(self) -> Competencia:
        """Competencia imediatamente anterior."""
        return self.mais_meses(-1)

    def meses_ate(self, outra: Competencia) -> int:
        """Meses de `self` ate `outra` (positivo quando `outra` e futura)."""
        return (outra.ano * 12 + outra.mes) - (self.ano * 12 + self.mes)

    def __str__(self) -> str:
        return f"{self.ano:04d}-{self.mes:02d}"

    def __lt__(self, outro: Competencia) -> bool:
        return (self.ano, self.mes) < (outro.ano, outro.mes)

    def __le__(self, outro: Competencia) -> bool:
        return (self.ano, self.mes) <= (outro.ano, outro.mes)

    def __gt__(self, outro: Competencia) -> bool:
        return (self.ano, self.mes) > (outro.ano, outro.mes)

    def __ge__(self, outro: Competencia) -> bool:
        return (self.ano, self.mes) >= (outro.ano, outro.mes)
