"""Modelos ORM do sped-service.

Importar este modulo dispara o registro de todas as classes no
`Base.metadata`, permitindo `Base.metadata.create_all`.
"""

from infrastructure.persistence.models.base import Base
from infrastructure.persistence.models.bem_cadastro_model import BemCadastroModel
from infrastructure.persistence.models.bem_componente_model import BemComponenteModel
from infrastructure.persistence.models.bem_movimento_model import BemMovimentoModel
from infrastructure.persistence.models.ciap_saldo_model import CiapSaldoModel
from infrastructure.persistence.models.empresa_0000_model import Empresa0000Model
from infrastructure.persistence.models.nota_entrada_item_model import NotaEntradaItemModel
from infrastructure.persistence.models.nota_entrada_model import NotaEntradaModel
from infrastructure.persistence.models.vinculo_bem_nfe_model import VinculoBemNfeModel

__all__ = [
    "Base",
    "BemCadastroModel",
    "BemComponenteModel",
    "BemMovimentoModel",
    "CiapSaldoModel",
    "Empresa0000Model",
    "NotaEntradaItemModel",
    "NotaEntradaModel",
    "VinculoBemNfeModel",
]
