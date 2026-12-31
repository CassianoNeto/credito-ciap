"""Domain service da verificacao do limite de apropriacao do regime.

No regime **Presumido**, a apropriacao do credito sobre imobilizado e
limitada (art. 26, §3º, III, Lei 9.249/1995). Quando o saldo remanescente
ultrapassa o limite, o sistema **sinaliza** - nunca trunca o saldo, porque
truncar esconderia um credito legitimo do cliente.

No regime **Real** nao ha limite: `excedeu_limite` e sempre falso.
"""

from __future__ import annotations

from decimal import Decimal

from contracts.common.tipos import RegimeTributario

from domain.value_objects.limite_apropriacao import LimiteApropriacao


class VerificarLimiteApropriacao:
    """Compara o saldo remanescente com o limite vigente do regime."""

    def verificar(
        self,
        *,
        saldo_final: Decimal,
        regime: RegimeTributario,
        limite: LimiteApropriacao | None,
    ) -> tuple[bool, tuple[str, ...]]:
        """Devolve `(excedeu_limite, avisos)` para a competencia apurada."""
        if not regime.limita_apropriacao or limite is None:
            return False, ()
        if saldo_final <= limite.valor:
            return False, ()

        aviso = (
            f"Saldo remanescente de {saldo_final} ultrapassa o limite de "
            f"{limite.valor} do regime {regime.value} (UF {limite.uf}). "
            f"O saldo nao foi truncado. Fundamento: {limite.fundamento_legal}."
        )
        return True, (aviso,)
