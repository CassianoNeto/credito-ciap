"""Limites operacionais do upload.

Centraliza os limites de tamanho, quantidade por minuto e mapeamento
tipo -> extensao de arquivo. Fica no dominio porque sao regras de negocio
que regem o que o servico aceita, nao configuracao de infra.
"""

from __future__ import annotations

from contracts.ingestao.arquivo import TipoArquivo

# Limite maximo por arquivo (200 MB). Acima disso, o upload e abortado
# **durante** a leitura em streaming - o arquivo nunca chega a ser
# materializado em memoria.
TAMANHO_MAXIMO_BYTES: int = 200 * 1024 * 1024

# Janela de rate limit (5.000 uploads por CNPJ por minuto).
ARQUIVOS_POR_JANELA_POR_CNPJ: int = 5_000
JANELA_RATE_LIMIT_SEGUNDOS: int = 60

# Tamanho do chunk usado na leitura em streaming. 1 MB equilibra latencia
# do SHA-256 e uso de memoria; e multiplo comum do `Multipart` do MinIO.
TAMANHO_CHUNK_LEITURA: int = 1024 * 1024

# Limite acima do qual o `SpooledTemporaryFile` despeja o buffer da memoria
# para o disco. 10 MB mantem o caso comum (XML) em memoria.
LIMITE_SPOOL_MEMORIA_BYTES: int = 10 * 1024 * 1024

EXTENSAO_POR_TIPO: dict[TipoArquivo, str] = {
    TipoArquivo.SPED_FISCAL: "txt",
    TipoArquivo.XML_ENTRADA: "xml",
}

# Prefixo do bucket no MinIO por CNPJ. Idempotente: o adapter cria
# sob demanda se nao existir.
PADRAO_BUCKET_CNPJ: str = "ciap-{cnpj}"
