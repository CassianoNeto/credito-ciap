"""Constantes do dominio de apuracao do CIAP.

Centralizadas aqui (regra 04 - constantes nunca duplicadas entre modulos).
"""

from __future__ import annotations

from decimal import Decimal

CEM_CENTAVOS = Decimal("0.01")
"""Escala de todos os valores monetarios (IN RFB 1.161/2004)."""

TOTAL_PARCELAS_CIAP = 48
"""Numero de parcelas de apropriacao do credito sobre imobilizado (rateio 1/48)."""

TOLERANCIA_CONCILIACAO = Decimal("0.01")
"""Divergencia maxima entre o saldo apurado e o declarado no G110 (regra 02)."""

MESES_POR_ANO = 12
"""Meses em um ano - usado no rateio 1/48 (12 parcelas por ano de rateio)."""
