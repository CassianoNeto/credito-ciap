# Spec 01 — Ingestion Service

## Objetivo

Receber uploads de **SPED Fiscal** (`.txt`) e **XML de NF-e/NFS-e/CT-e** (`.xml`)
das 400 empresas, validar **formato + idempotência**, gravar os brutos no
**MinIO** e publicar o job no **Redis Streams** consumido pelo
`processing-worker`.

## Contratos (em `shared/contracts/`)

Reaproveita os já existentes e adiciona:

```python
# contracts/ingestao/arquivo.py (já existe)

class UploadArquivoRequest(BaseModel):
    cnpj: str                    # CNPJ da empresa dona do arquivo
    tipo: TipoArquivo            # SPED_FISCAL | XML_ENTRADA
    competencia: str            # "AAAA-MM"
    nome_original: str

class ArquivoResponse(BaseModel):
    id: str                      # UUID
    cnpj: str
    tipo: TipoArquivo
    competencia: str
    nome_original: str
    sha256: str                  # sha256 do conteúdo bruto (idempotência)
    tamanho_bytes: int
    status: StatusArquivo        # RECEBIDO | VALIDADO | EM_PROCESSAMENTO | PROCESSADO | ERRO
    tentativas: int
    erro_texto: str | None
    criado_em: datetime
    processado_em: datetime | None

# Novo neste spec — payload do job publicado no Redis Streams
class JobIngestao(BaseModel):
    arquivo_id: str
    cnpj: str
    tipo: TipoArquivo
    competencia: str
    idempotency_key: str         # sha256 (compartilhado com o worker)
    trace_id: str
```

## Fronteira e camadas

```
interfaces/http/routers/arquivos.py   (POST /api/v1/ingestao/arquivos)
   │
application/use_cases/registrar_upload.py
   ├─ validar_cnpj_e_competencia
   ├─ calcular_sha256
   ├─ verificar idempotencia (SELECT sha256 FROM arquivos WHERE ...)
   ├─ persistir no SQLite local (ingestion.sqlite)
   ├─ enviar bytes para o MinIO (bucket ciap-{cnpj}, key sha256)
   └─ publicar JobIngestao no stream "ciap:jobs" via FilaPublicacao
   │
infrastructure/
   adapters/
      storage_minio.py          # port Armazenamento (Protocol)
      fila_publicacao_redis.py  # port FilaPublicacao (Protocol)
   persistence/
      sqlalchemy_arquivo_repository.py
```

## Portas

```python
class Armazenamento(Protocol):
    async def guardar(self, cnpj: str, sha256: str, conteudo: bytes) -> str: ...
    async def abrir(self, cnpj: str, sha256: str) -> bytes: ...

class FilaPublicacao(Protocol):
    async def publicar(self, job: JobIngestao) -> str: ...   # retorna o id da mensagem
```

## Regras do domínio

- **Idempotência**: `UNIQUE(cnpj, competencia, tipo_arquivo, sha256)`. Upload
  repetido devolve `200` com o `arquivo_id` já existente (não cria duplicata).
- **Validação de formato**:
  - `SPED_FISCAL`: a primeira linha deve começar com `|0000|` (registro 0000).
  - `XML_ENTRADA`: raiz `nfeProc` (NF-e), `NFe` (NF-e avulsa), `CTe` ou `consultaLote`.
- **Limite de tamanho**: 200 MB por arquivo (acima disso → `422` com
  `ARQUIVO_MUITO_GRANDE`); 5.000 arquivos por upload por minuto por CNPJ
  (anti-abuso).
- **Status**: `RECEBIDO` (HTTP 202) → o upload não bloqueia o processamento.
- **Trace id**: gerado no gateway e propagado até o stream; o worker
  correlaciona logs.

## Casos de borda (obrigatórios nos testes)

1. Upload repetido do mesmo arquivo → `200` com `arquivo_id` original.
2. Upload com CNPJ inválido → `422 CNPJ_INVALIDO`.
3. Competência fora do padrão `AAAA-MM` → `422 COMPETENCIA_INVALIDA`.
4. Tipo desconhecido → `422 TIPO_INVALIDO`.
5. SPED sem registro `|0000|` na primeira linha → `422 SPED_FORMATO_INVALIDO`.
6. MinIO indisponível no momento do upload → `502 DESTINO_INDISPONIVEL` (a
   transação SQLite é revertida).
7. CNPJ da carteira fora do escopo do usuário → `403 PERMISSAO_NEGADA`
   (RBAC do gateway já entrega o `X-User-Scope`; o serviço aplica no SQL).
8. Bucket do CNPJ não existe → o adapter cria on demand (idempotente).

## Critérios de aceite

- `POST /api/v1/ingestao/arquivos` retorna `202` em < 300 ms (p95) para
  arquivos de até 5 MB.
- Idempotência validada por teste de regressão.
- Lock por CNPJ **não** se aplica aqui — ingestão é por CNPJ e o MinIO usa
  prefixos por CNPJ.
- Nenhum serviço lê o SQLite do ingestion (isolamento por design).
- Cobertura ≥ 80% em `domain/` e `application/`.
