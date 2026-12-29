# Regras de Arquitetura de Microsserviços

## 1. Isolamento Total de Serviços

Cada microsserviço vive em `services/<nome_servico>/`, com seu próprio `pyproject.toml`, `domain/`, `application/`,
`infrastructure/` e `interfaces/` (API).

```
services/companies-service/
├── domain/              # regras de negócio puras — não importa nada externo
├── application/         # casos de uso + ports (interfaces de saída)
├── infrastructure/      # SQLite, filas, storage, adapters
├── interfaces/          # HTTP (FastAPI) e consumidores de fila
├── core/                # config, logging, erros, container de DI
├── migrations/          # Alembic
├── tests/
├── pyproject.toml
└── Dockerfile
```

**Regra de dependência (a mais importante):** as dependências apontam para dentro.
`interfaces` → `application` → `domain`. O `domain` **não importa** FastAPI, SQLite, Polars, Redis nem qualquer
biblioteca de I/O.

## 2. Banco de Dados por Serviço/Domínio

Proibido compartilhar banco de dados diretamente entre microsserviços. Comunicação apenas via HTTP/REST ou
eventos/fila (ex.: SQLite em modo WAL como broker leve ou Redis/SSE).

### Isolar fisicamente o dado

- **Um arquivo de banco por serviço**, com volume Docker dedicado. Nada de `sqlite:///shared.db` compartilhado.
- Para o serviço de processamento (alta massa), o padrão é **um arquivo SQLite por CNPJ**:
  `/data/companies/{cnpj}/sped.sqlite` e `/data/companies/{cnpj}/xml.sqlite`.
  Isso elimina contenção de escrita por construção — cada CNPJ é gravado por **um único worker**.
- Usuário/credencial por serviço. Nenhum serviço lê o arquivo de outro.

### PRAGMA obrigatório em toda conexão SQLite

```sql
PRAGMA journal_mode = WAL;      -- leitores não bloqueiam o escritor
PRAGMA synchronous = NORMAL;    -- equilíbrio-safe para volume alto
PRAGMA foreign_keys = ON;       -- integridade referencial
PRAGMA busy_timeout = 30000;    -- 30s de espera sob lock, em vez de "database is locked"
PRAGMA temp_store = MEMORY;
PRAGMA cache_size = -64000;     -- 64MB de page cache
```

> **Restrição do projeto: não pode haver escrita concorrente no mesmo arquivo SQLite.** Combinado com o lock por CNPJ
> (§4), cada arquivo tem exatamente um escritor por vez. Leitura concorrente é segura em WAL.

### Caminho de migração

SQLite no MVP, **PostgreSQL** quando o volume justify. Para não-travar essa migração:

- O domínio não conhece o driver. Repositórios implementam **ports** (`Protocol`).
- Todo acesso a banco passa por `infrastructure/persistence/repositories/`.
- Nenhum SQL crudo fora dos repositories; nada de `text()` com SQL montado por f-string.
- Migração para Postgres deve ser **transparente** para `domain/` e `application/`.

## 3. Sem Importação Cruzada

Um serviço não pode importar código interno de outro serviço. Contratos compartilhados (schemas Pydantic/DTOs de
eventos) ficam em `shared/contracts/`.

- `shared/contracts/` é **puro**: só Pydantic models / dataclasses de evento. Sem lógica, sem ORM, sem dependência
  de framework web.
- Proibido `from services.outro import ...`. Communication via HTTP client ou evento.
- Contrato alterado = evento com impacto em todos os consumidores → exige versão (`v1`, `v2`) e atualização coordenada.
- Endpoint novo de leitura em outro serviço é adicionado como **port** no `application/ports/` do consumidor, com
  adapter HTTP em `infrastructure/adapters/`. Assim, trocar REST por gRPC não toca domínio nem casos de uso.

### Modelo de referência por serviço

| Serviço | Responsabilidade | Banco |
|---|---|---|
| `api-gateway` | Entrada: valida JWT, RBAC, escopo por CNPJ, roteia, limita taxa | — (stateless) |
| `auth-service` | Credenciais, papéis, escopo de carteira; adapter para IdP externo | `auth.sqlite` |
| `companies-service` | Cadastro das 400 empresas (CNPJ, razão social, UF, regime, contador) | `companies.sqlite` |
| `ingestion-service` | Recebe upload SPED/XML, valida, grava no storage, enfileira | `ingestion.sqlite` |
| `processing-worker` | Worker assíncrono; processa por empresa; **lock por CNPJ** | por CNPJ |
| `sped-service` | Parse e persistência do SPED Fiscal | por CNPJ |
| `xml-service` | Parse e persistência dos XMLs de entrada | por CNPJ |
| `matching-service` | Cruzamento SPED × XML → candidatos a imobilizado omitido | por CNPJ |
| `credit-service` | Apuração do crédito (CIAP), saldos, rateio 1/48 | por CNPJ |
| `analytics-service` | Projeções gerenciais, drill-down, stream SSE | `analytics.sqlite` |
| `notification-service` | Alertas de divergência e de progresso | `notification.sqlite` |

## 4. Processamento Não-Bloqueante

A ingestão de SPED e XML nunca deve bloquear o thread da API nem a leitura dos dados já processados. Toda empresa
concluída deve ser persistida e liberada imediatamente para consulta no dashboard.

### Como é garantido

- **Fila** (Redis Streams, ou SQLite-Fila se o broker leve for adotado). O upload responde `202 Accepted` com
  `file_id`; o processamento roda fora do ciclo da requisição.
- **Lock por CNPJ** (`SET lock:cnpj:{cnpj} NX PX`): no máximo 1 job ativo por CNPJ; CNPJs distintos correm em
  paralelo. Se o lock não é adquirido, o job vai para a fila de espera por CNPJ e é reagendado — sem polling
  agressivo.
- **Isolamento de escrita por CNPJ**: como cada CNPJ tem seu próprio arquivo SQLite (§2), o lock por CNPJ também
  garante o "um escritor por arquivo".
- **Leitura nunca espera escrita**: WAL permite leitura concorrente sem bloqueio; o dashboard lê de **projeções**
  (`analytics.sqlite`), nunca do estado transacional do worker.
- **Falha isolada por CNPJ**: erro em 1 empresa não interrompe as outras 399. O arquivo bruto permanece no storage e
  o job entra em retry com backoff e, esgotado, dead-letter.
- **Idempotência**: reprocessar o mesmo `CNPJ + Competencia` é seguro. Chave `(cnpj, competencia, tipo_arquivo,
  sha256)`.

### Contrato de status

```
GET /api/v1/companies/{cnpj}/status          -> status da empresa (sem bloquear)
GET /api/v1/processing/stream                -> SSE com progresso de todas as empresas
GET /api/v1/processing/companies/{cnpj}/events -> SSE por empresa
```

A tabela `processing.status_empresa` é atualizada por **evento** do worker e é o que alimenta o dashboard. É
persistida **antes** de o worker liberar a próxima etapa, garantindo que "concluída" já é consultável.

## 5. Streaming de Progresso

O status de processamento deve ser exposto via Server-Sent Events (SSE) ou WebSocket para alimentação em tempo real
da interface lúdica no Angular.

### Contrato do evento SSE

```
event: progresso
data: {"cnpj":"12345678000199","etapa":"CRUZANDO_XML","percentual":62,
       "itens_total":1840,"itens_processados":1141,"mensagem":"Cruzando XML...",
       "atualizado_em":"2026-12-29T12:00:00Z","versao":37}
```

- Campos obrigatórios: `cnpj`, `etapa`, `percentual`, `atualizado_em`, `versao`.
- `versao` é monotônica por CNPJ — o cliente descarta eventos fora de ordem.
- **Heartbeat**: comentário `: ping` a cada 15s para manter a conexão viva atrás de proxy.
- `id:` no evento (o `event_id` da origem) permite `Last-Event-ID` para retomar do ponto após reconexão.
- Pub/Sub do Redis → `analytics-service` → SSE ao browser. O worker **não** fala com o browser.

### Etapas (state machine explícita no domínio)

```
NA_FILA -> LENDO_SPED -> PARSEANDO_SPED -> LENDO_XML -> CRUZANDO_XML
        -> CALCULANDO_CIAP -> CONCLUIDA
        (qualquer) -> COM_ALERTA | ERRO
```

- Transição inválida → `TransicaoDeStatusInvalida` (erro de domínio), nunca update direto no banco.
- `CONCLUIDA` e `COM_ALERTA` liberam imediatamente a empresa para o dashboard.

## 6. Contratos entre serviços

```
shared/contracts/
├── common/      # paginação, envelope de erro, tipos base (Money, CNPJ, Competencia)
├── empresas/    # contratos de companies-service
├── sped/        # contratos de sped-service
├── xml/         # contratos de xml-service
├── credito/     # contratos de credit-service
└── analytics/   # contratos de analytics-service
```

- DTO de entrada (`*Create`, `*Update`, `*Query`) separado do de saída (`*Response`, `*Summary`).
- Eventos de fila/stream com `schema_version` explícito.
- Valores monetários e percentuais em **`Decimal`** — nunca `float`.
- Mudança compatível dentro de `v1` é aditiva. Remover campo ou mudar tipo exige `v2`.

## Checklist antes de criar um serviço novo

- [ ] Existe serviço dono da responsabilidade? (Não duplique.)
- [ ] A fronteira se justifica por volume, ritmo de deploy ou segurança?
- [ ] O contrato está em `shared/contracts/` **antes** da implementação?
- [ ] O banco/volume é exclusivo do serviço?
- [ ] Existe caso de uso de domínio que faz sentido aqui?
