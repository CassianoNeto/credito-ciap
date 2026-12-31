"""Modelos ORM do credit-service.

O import agregado garante que `Base.metadata.create_all` crie **todas** as
tabelas: um model nao importado aqui nao existiria no banco.
"""

from infrastructure.persistence.models.base import Base
from infrastructure.persistence.models.parametro_tributario_model import (
    ParametroTributarioModel,
)
from infrastructure.persistence.models.parcela_ciap_model import ParcelaCiapModel
from infrastructure.persistence.models.saldo_ciap_model import SaldoCiapModel

__all__ = [
    "Base",
    "ParametroTributarioModel",
    "ParcelaCiapModel",
    "SaldoCiapModel",
]
