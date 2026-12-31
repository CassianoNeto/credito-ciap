"""DTOs da camada de aplicacao do credit-service.

Entrada e saida dos casos de uso. Nao contem regra de negocio: apenas
transportam os dados entre a interface HTTP e o dominio.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from contracts.common.tipos import RegimeTributario

from application.ports.credito import ParcelaApurada
from domain.constantes import TOLERANCIA_CONCILIACAO
from domain.entities.saldo_ciap import SaldoCiap
from domain.value_objects.competencia import Competencia


@dataclass(frozen=True, slots=True)
class ApurarCiapComando:
    """Pedido de apuracao do credito de uma empresa em uma competencia."""

    cnpj: str
    competencia: Competencia
    uf: str
    regime: RegimeTributario


@dataclass(frozen=True, slots=True)
class DivergenciaConciliacao:
    """Divergencia entre o saldo declarado no G110 e o apurado pelo sistema.

    Tolerancia de R$ 0,01 (regra 02): acima disso e divergencia a
    reportar, nao a absorver.
    """

    saldo_declarado: Decimal
    saldo_calculado: Decimal
    diferenca: Decimal
    tolerancia: Decimal = TOLERANCIA_CONCILIACAO

    @property
    def within_tolerancia(self) -> bool:
        """Verdadeiro quando a divergencia cabe na tolerancia."""
        return abs(self.diferenca) <= self.tolerancia


@dataclass(frozen=True, slots=True)
class ResultadoApuracaoBens:
    """Totais apurados a partir dos bens e movimentos do Bloco G."""

    entradas: Decimal
    estornos: Decimal
    perdas: Decimal
    parcelas_apropriadas: tuple[ParcelaApurada, ...]
    indice_participacao_medio: Decimal | None
    avisos: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ApurarCiapResultado:
    """Apuracao completa do credito para um periodo."""

    cnpj: str
    competencia_inicial: Competencia
    competencia_final: Competencia
    saldo: SaldoCiap
    parcelas: tuple[ParcelaApurada, ...]
    indice_participacao_medio: Decimal | None
    tempo_apropriacao_meses: int
    avisos: tuple[str, ...]
    conciliacao: DivergenciaConciliacao | None = None


__all__ = [
    "ApurarCiapComando",
    "ApurarCiapResultado",
    "DivergenciaConciliacao",
    "ResultadoApuracaoBens",
]
