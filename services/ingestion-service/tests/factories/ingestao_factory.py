"""Fixtures e factories reutilizaveis nos testes."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

from contracts.ingestao.arquivo import StatusArquivo, TipoArquivo

from domain.entities.arquivo import Arquivo
from domain.value_objects.cnpj import CNPJ
from domain.value_objects.competencia import Competencia


def cnpj_valido(base: str) -> str:
    """Gera CNPJ valido (com DV modulo 11) a partir de 12 digitos base."""
    pesos1 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    pesos2 = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    base = (base + "0" * 12)[:12]

    def dv(b: str, pesos: tuple[int, ...]) -> str:
        s = sum(int(d) * p for d, p in zip(b, pesos, strict=True))
        r = s % 11
        return "0" if r < 2 else str(11 - r)

    return base + dv(base, pesos1) + dv(base + dv(base, pesos1), pesos2)


def sha256_hex(content: bytes) -> str:
    """SHA-256 em hex de um bloco de bytes."""
    return hashlib.sha256(content).hexdigest()


def arquivo_factory(
    *,
    id_: str = "test-id-1",
    cnpj: CNPJ | None = None,
    tipo: TipoArquivo = TipoArquivo.SPED_FISCAL,
    competencia: Competencia | None = None,
    nome: str = "sped.txt",
    sha256: str = "a" * 64,
    tamanho: int = 1024,
    status: StatusArquivo = StatusArquivo.RECEBIDO,
    criado_em: datetime | None = None,
) -> Arquivo:
    """Constroi uma entidade Arquivo para testes."""
    return Arquivo(
        id=id_,
        cnpj=cnpj or CNPJ(cnpj_valido("123456780001")),
        tipo=tipo,
        competencia=competencia or Competencia.de_string("2026-12"),
        nome_original=nome,
        storage_key=f"12345678000195/2026-12/{tipo.value}/{sha256}.txt",
        sha256=sha256,
        tamanho_bytes=tamanho,
        status=status,
        criado_em=criado_em or datetime(2026, 12, 30, tzinfo=UTC),
    )


def sped_valido(conteudo_linhas: int = 3) -> bytes:
    """Conteudo de SPED valido para testes."""
    linhas = [b"|0000|0100|EMPRESA EXEMPLO|"]
    for i in range(1, conteudo_linhas + 1):
        linhas.append(f"|0001|{i:03d}|".encode("ascii"))
    return b"\r\n".join(linhas) + b"\r\n"


def xml_nfe_valido(chave: str = "1" * 44) -> bytes:
    """Conteudo de NF-e valido para testes."""
    return (
        b'<?xml version="1.0"?><nfeProc versao="4.00">'
        b'<NFe xmlns="http://www.portalfiscal.inf.br/nfe">'
        b'<infNFe Id="NFe' + chave.encode("ascii") + b'">'
        b"<ide><cUF>35</cUF></ide>"
        b"</infNFe></NFe></nfeProc>"
    )
