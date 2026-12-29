# Spec 06 — Analytics Service

## Objetivo

Consumir o **Pub/Sub do Redis** (`ciap:progresso`, `ciap.divergencia`,
`ciap.credito`) publicado pelos demais serviços, manter uma **projeção
agregada** (SQLite `analytics.sqlite`) e expô-la:

- HTTP REST para os cards do dashboard (resumo, lista de divergências).
- **Server-Sent Events** (`/api/v1/processamento/stream`) para o feed
  em tempo real do `processing.component.ts`.

## Fronteira e camadas

```
interfaces/http/routers/processamento.py    (GET /api/v1/processamento/{stream,resumo,status})
interfaces/http/routers/analitica.py        (GET /api/v1/analitica/*)
   │
application/use_cases/projetar_progresso.py
application/use_cases/projetar_divergencia.py
   │
infrastructure/
   adapters/
     pubsub_redis_subscriber.py            (consumer assincrono, atualiza SQLite)
     sse_emitter.py                        (mantém conexões SSE abertas)
   persistence/sqlite_projection_repository.py
```

## Eventos consumidos

| Canal | Publicador | Payload | Ação |
|---|---|---|---|
| `ciap:progresso` | `processing-worker` | `EventoProcessamento` | Upsert em `status_empresa` |
| `ciap.divergencia.criada` | `matching-service` | `DivergenciaImobilizado` | Upsert em `divergencia` |
| `ciap.credito.apurado` | `credit-service` | `ApuracaoCiap` | Upsert em `apuracao` |

> Canais em **snake_case** por consistência com o resto do projeto.

## Layout SQLite (projeção)

```sql
CREATE TABLE IF NOT EXISTS status_empresa (
    cnpj TEXT PRIMARY KEY,
    etapa TEXT NOT NULL,
    status TEXT NOT NULL,
    versao INTEGER NOT NULL,
    percentual TEXT NOT NULL,
    competencia TEXT,
    atualizado_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS divergencia (
    id TEXT PRIMARY KEY,
    cnpj TEXT NOT NULL,
    chave_nfe TEXT NOT NULL,
    numero_item INTEGER NOT NULL,
    codigo_produto TEXT,
    ncm TEXT,
    cfop TEXT,
    valor_item TEXT,
    competencia TEXT NOT NULL,
    tipo TEXT,
    severidade TEXT,
    confianca TEXT,
    impacto_fiscal_estimado TEXT,
    detectado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_divergencia_cnpj_competencia ON divergencia(cnpj, competencia);
CREATE TABLE IF NOT EXISTS resumo_processamento (
    total_empresas INTEGER NOT NULL,
    pendentes INTEGER NOT NULL,
    em_processamento INTEGER NOT NULL,
    concluidas INTEGER NOT NULL,
    com_alerta INTEGER NOT NULL,
    com_erro INTEGER NOT NULL,
    percentual_concluido TEXT NOT NULL,
    atualizado_em TEXT NOT NULL
);
```

## SSE

- Endpoint: `GET /api/v1/processamento/stream` → `text/event-stream`.
- Mensagens no formato `data: {...}\n\n` (JSON).
- **Heartbeat**: `: ping\n\n` a cada 15 s (mantém o proxy aberto).
- **Reconexão**: cliente envia `Last-Event-ID`; o serviço envia o delta
  a partir daquele id.
- **Idempotência**: cada evento carrega `schema_version` e `versao` por
  CNPJ — o cliente descarta fora de ordem.
- O gateway **preserva o prefixo** `/api/v1/processamento` ao repassar;
  o streaming não deve bufferar (`aiter_bytes()` no adapter).

## Concorrência

- Vários consumidores do Pub/Sub no mesmo serviço: usar **grupos de
  consumidores** no Redis Streams (similar ao worker) ou
  **fan-out** por canal Pub/Sub (cada subscriber recebe a cópia).
- Para esta spec, fan-out Pub/Sub é suficiente: o `analytics-service`
  é o único subscriber do canal.

## API exposta

- `GET /api/v1/processamento/stream` (SSE; auth via gateway).
- `GET /api/v1/processamento/resumo` (JSON do `ResumoProcessamento`).
- `GET /api/v1/processamento/empresas/{cnpj}/status` (`ProgressoEmpresa`).
- `GET /api/v1/analitica/portfolio` (cards do dashboard).
- `GET /api/v1/analitica/divergencias?cnpj=...&competencia=...&severidade=...`.

## Performance

- **Projeção é o gargalo de leitura**: o dashboard nunca consulta os
  serviços de domínio. SSE fan-out: < 100 ms entre evento publicado e
  cliente notificado (p99).

## Casos de borda (obrigatórios nos testes)

1. Cliente SSE desconecta no meio de um frame → não vaza memória; o
   emitter limpa o cliente do set.
2. Evento com `versao` inferior à última → ignorado.
3. Resumo solicitado antes de qualquer evento → devolve zeros com
   `atualizado_em` igual à inicialização do serviço.
4. Pub/Sub fora do ar no startup → o serviço sobe mesmo assim (degradação
   elegante); reconecta automaticamente.
5. Cliente SSE atrás de proxy corporativo → o heartbeat `: ping` impede o
   timeout de 60 s.
6. Card de "saldo de crédito" total calculado a partir das apurações:
   divergência > R$ 0,01 entre a soma das apurações e o `ResumoProcessamento.comAlerta`
   é uma divergência de relatório (alerta interno, não falha 500).

## Critérios de aceite

- `test_deve_publicar_evento_sse_em_menos_de_100ms` passa.
- `test_deve_descartar_evento_com_versao_inferior` passa.
- `test_deve_reconectar_no_cliente_via_last_event_id` passa.
- Cobertura ≥ 80% em `domain/` e `application/`.
