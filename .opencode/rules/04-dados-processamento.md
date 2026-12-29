# 04 — Dados, Processamento e Escala

Este projeto processa **400 empresas × 60 meses** de SPED Fiscal + volume equivalente de XMLs. A massa é grande e o
processamento precisa ser **observável, tolerante a falhas, incremental e não-bloqueante**.

## Estratégia de armazenamento

| Dado | Onde | Por quê |
|---|---|---|
| SPED/XML **brutos** (arquivo original) | MinIO (S3-compatible) | Imutável, barato, re-processável |
| Registros **parseados** | SQLite por serviço (por CNPJ no worker) | Consultável, isolado por empresa |
| Fila / cache / lock / pub-sub | Redis | Baixa latência, sem disco |
| Projeções analíticas | SQLite do `analytics-service` | Dashboards sem fan-out |

> **Regra**: o arquivo bruto é a **fonte da verdade**. Se o parser mudar, reprocessa-se do bruto. Nunca se edita
> registro parseado para corrigir dado.

## Isolamento de banco

Cada serviço tem **banco e volume próprios**. Nada compartilhado. Ver `01-arquitetura-microservicos.md` §2 para os
PRAGMAs obrigatórios e o caminho de migração para PostgreSQL.

## Modelagem do dado de arquivo

```sql
-- ingestion.files
CREATE TABLE files (
    id            TEXT PRIMARY KEY,
    empresa_id    TEXT NOT NULL REFERENCES empresas(id),
    tipo          TEXT NOT NULL CHECK (tipo IN ('SPED_FISCAL','XML_ENTRADA')),
    competencia   TEXT NOT NULL,          -- 'AAAA-MM'
    nome_original TEXT NOT NULL,
    storage_key   TEXT NOT NULL UNIQUE,
    sha256        TEXT NOT NULL,
    tamanho_bytes INTEGER NOT NULL,
    status        TEXT NOT NULL,          -- RECEBIDO|VALIDADO|EM_PROCESSAMENTO|PROCESSADO|ERRO
    tentativas    INTEGER NOT NULL DEFAULT 0,
    erro_texto    TEXT,
    criado_em     TEXT NOT NULL,
    processado_em TEXT
);
CREATE INDEX idx_files_empresa_competencia ON files (empresa_id, competencia);
CREATE INDEX idx_files_status ON files (status);

-- ingestion.file_erros (erros de validação/parse, linha a linha)
CREATE TABLE file_erros (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id  TEXT NOT NULL REFERENCES files(id),
    linha    INTEGER,
    codigo   TEXT NOT NULL,
    mensagem TEXT NOT NULL,
    contexto TEXT            -- JSON
);
```

- `sha256` garante **idempotency**: reenvio do mesmo arquivo não reprocessa.
- `storage_key` determinística: `{empresa_id}/{competencia}/{tipo}/{sha256}.{ext}` — sem colisão, idempotente.
- `competencia` como `'AAAA-MM'` (TEXT) — ordenável lexicograficamente e compacto.

## Ciclo de vida do processamento

```
RECEBIDO ──▶ VALIDADO ──▶ EM_PROCESSAMENTO ──▶ PROCESSADO
                 │                │
                 └──▶ ERRO ◀──────┘
```

- Transições válidas são um **state machine** explícito no domínio (`domain/services/transicao_status.py`).
- Transição inválida → `TransicaoDeStatusInvalida` (erro de domínio).
- `ERRO` guarda `erro_texto` e `tentativas`. Retry com backoff exponencial (1m, 5m, 15m, 1h), até 5 tentativas;
  depois fica em **dead-letter** para reprocessamento manual.

## Controle de concorrência por CNPJ — requisito crítico

**Motivo**: 400 empresas processadas em paralelo. O worker não pode processar a mesma empresa duas vezes
simultaneamente (corrromperia rateio, saldo e divergências), mas empresas diferentes **precisam** correr em paralelo —
e o dashboard/SSE do `analytics-service` **não pode ser bloqueado** por isso.

### Estratégia: lock distribuído por CNPJ no `processing-worker`

```
chave: lock:cnpj:{cnpj}          (Redis)
valor: { worker_id, arquivo_id, acquired_at }
```

- Aquisição atômica: `SET lock:cnpj:{cnpj} {payload} NX PX 1800000` (30 min).
- **Heartbeat** de renovação a cada 10 min enquanto o job está vivo (`PEXPIRE`).
- Lock não adquirido → job vai para a **fila de espera por CNPJ** (`pending:by_cnpj`) e é **reagendado** — sem
  polling agressivo.
- TTL menor que o tempo máximo de processamento? Não: se o worker morre, o lock expira e o job é retomado.

### Invariantes

1. **No máximo 1 job ativo por CNPJ** → garantido pelo lock.
2. **Jobs de CNPJs distintos rodam em paralelo.**
3. **Consultas de leitura nunca bloqueiam** — leem projeções (`analytics.sqlite`), não o estado transacional.
4. **O usuário sempre pode consultar o que já foi processado**, mesmo com as 400 empresas em fila.
5. **Um arquivo SQLite, um escritor** — cada CNPJ tem seu próprio arquivo, então o lock por CNPJ também resolve a
   contenção de escrita do SQLite.

## Projeção de status

```sql
-- analytics.status_empresa  (projection, alimentada por evento)
CREATE TABLE status_empresa (
    cnpj               TEXT NOT NULL,
    competencia        TEXT NOT NULL,
    status             TEXT NOT NULL,
    percentual         REAL NOT NULL,
    etapa_atual        TEXT NOT NULL,
    mensagem           TEXT,
    itens_total        INTEGER,
    itens_processados  INTEGER,
    divergencias       INTEGER,
    erro_texto         TEXT,
    atualizado_em      TEXT NOT NULL,
    versao             INTEGER NOT NULL,
    PRIMARY KEY (cnpj, competencia)
);
```

- Atualizada por **evento** do worker (`processamento.etapa_concluida`), consumida pelo `analytics-service`.
- Escrita com **upsert**; coluna `versao` resolve ordem de entrega (evento com versão menor é descartado).
- É essa tabela que alimenta o "jogo da progressão" do front.

## Processamento assíncrono

- **Fila**: Redis Streams (consumer groups). `XREADGROUP` no consume, `XACK` manual no sucesso,
  `XAUTOCLAIM` para recuperar jobs de consumer morto (evita job preso).
- **Mensagem**: JSON versionado (`schema_version`), com `trace_id` e `idempotency_key`.
- **Idempotência**: toda escrita do worker é idempotente por `idempotency_key` — reexecução não duplica.
- **Streaming de progresso**: worker publica no Redis Pub/Sub (`processing:progress:{cnpj}`) →
  `analytics-service` repassa via **SSE** ao front. Sensação de "coisa andando" sem polling.

## Bulk / performance

- `executemany` / `INSERT ... ON CONFLICT DO UPDATE` em lote, dentro de **uma** transação por arquivo.
- Streaming de arquivos grandes (SPED/XML de 5 anos pode ter centenas de MB): **nunca** ler o arquivo inteiro na
  memória — parser iterativo linha a linha.
- Processamento de um arquivo: **streaming**, emitindo eventos de progresso a cada N registros.
- Se o parser mudar, reprocessa a partir do bruto — o `sha256` evita re-download.

## Cache

- Redis, TTL explícito por tipo de dado.
- **Chaves namespaced**: `cache:{servico}:{recurso}:{id}:{v}` — invalidação por prefixo.
- Só cachear o que é **caro** e **tolerante a staleness** (parâmetros tributários, cadastro de empresa).
- Nada de cache para dados de processamento (são writes).

## Migrações

- Alembic por serviço (`migrations/`), um `alembic.ini` por serviço.
- `alembic revision -m "..."` → **revisar manualmente** → `alembic upgrade head`.
- Migração **sempre** compatível com a versão anterior da aplicação (expand/contract):
  1. **Expand**: adiciona coluna/tabela nova (sem remover a antiga).
  2. **Migrate**: backfill em lote.
  3. **Contract**: remove a coluna antiga (em deploy posterior).
- Migração destrutiva (drop column) exige revisão humana explícita.
- Rodar migração no startup do serviço é aceitável no MVP (idempotente); em produção, job dedicado.
