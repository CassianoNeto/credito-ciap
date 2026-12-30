"""Iterador de linhas do SPED Fiscal em chunks.

Itera sobre o conteudo do arquivo em pedacos de `chunk_size` bytes (padrao 1 MB)
e produz linhas (separadas por CRLF) sem carregar o arquivo inteiro em
memoria. A linha parcial entre chunks e acumulada internamente.
"""

from __future__ import annotations

from collections.abc import Iterator


def iterar_linhas(conteudo: bytes, *, chunk_size: int = 1 << 20) -> Iterator[bytes]:
    """Itera sobre as linhas (separadas por `\r\n`) em chunks de 1 MB.

    Args:
        conteudo: bytes do arquivo SPED inteiro (ja carregado em memoria pelo
            chamador - o uso tipico e arquivo ate algumas centenas de MB;
            para volumes maiores, o caso de uso baixa em chunks do MinIO
            e persiste o conteudo temporariamente em `tempfile`).
        chunk_size: tamanho do chunk de iteracao interna (default 1 MB).

    Yields:
        Cada linha como `bytes`, sem o separador `\r\n`.
    """
    acumulado = b""
    for inicio in range(0, len(conteudo), chunk_size):
        pedaco = conteudo[inicio : inicio + chunk_size]
        acumulado += pedaco
        while b"\r\n" in acumulado:
            linha, acumulado = acumulado.split(b"\r\n", 1)
            yield linha
    if acumulado:
        yield acumulado
