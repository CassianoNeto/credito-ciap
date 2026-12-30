"""Contratos do sped-service (parser e API HTTP do Bloco G do SPED Fiscal)."""

from contracts.sped.processar_response import (
    ErroProcessamento,
    ProcessarArquivoSpedRequest,
    ProcessarArquivoSpedResponse,
)
from contracts.sped.registros import (
    MovimentoCIAP,
    Registro0000,
    Registro0300,
    Registro0305,
    RegistroC100,
    RegistroC170,
    RegistroG110,
    RegistroG125,
    RegistroG130,
    RegistroG140,
)

__all__ = [
    "ErroProcessamento",
    "MovimentoCIAP",
    "ProcessarArquivoSpedRequest",
    "ProcessarArquivoSpedResponse",
    "Registro0000",
    "Registro0300",
    "Registro0305",
    "RegistroC100",
    "RegistroC170",
    "RegistroG110",
    "RegistroG125",
    "RegistroG130",
    "RegistroG140",
]
