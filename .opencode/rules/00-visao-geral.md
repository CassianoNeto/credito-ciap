# 00 — Visão Geral do Projeto

## Contexto de negócio

Sistema de controle do **crédito de ICMS sobre imobilizado** (CIAP — Controle do Crédito de ICMS sobre Ativo Permanente)
para os clientes de um escritório de contabilidade.

- **Escopo**: todas as empresas da carteira (~**400 empresas**), regimes **Real** e **Presumido**.
- **Volume**: **5 anos** (60 competências) de **SPED Fiscal** por empresa, além do volume de **XMLs de entrada**
  (NF-e, NFS-e, CT-e) do mesmo período.
- **Objetivo primário**: identificar **aquisições de imobilizado não escrituradas no SPED Fiscal** — entradas de bens
  de uso no XML que não encontraram contrapartida nos registros de imobilizado (Bloco G) / CIAP, gerando risco de
  perda de crédito de ICMS.
- **Objetivo secundário**: apurar e acompanhar o crédito de ICMS sobre imobilizado (saldo, movimentação, saldo
  remanescente, rateio 1/48) e apresentar em **duas camadas**: visão gerencial (dashboard consolidado, drill-down até
  o detalhe da nota).

## Stack (decidida)

| Camada | Tecnologia |
|---|---|
| Frontend | Angular 18+ (standalone, signals, control flow `@if`/`@for`, lazy loading) |
| Backend | Python 3.12+ + FastAPI + Pydantic v2 + SQLAlchemy 2 (async) + Polars |
| Banco | **SQLite por serviço** (WAL + FKs), **um arquivo por CNPJ** no worker · PostgreSQL como caminho de migração |
| Fila / cache / lock / pub-sub | Redis 7 (Streams, Pub/Sub, `SET NX PX`) |
| Storage de arquivos | MinIO (S3-compatible) — arquivos brutos SPED/XML |
| Orquestração | Docker Compose + Makefile (Kubernetes fora do escopo desta fase) |
| Observabilidade | OpenTelemetry + Prometheus + Grafana + Loki |

## Repositório

Monorepo com isolamento por serviço:

```
.
├── .opencode/            # rules, hooks, skills e config do OpenCode
├── shared/contracts/     # contratos entre microsserviços (fonte única de verdade)
├── services/<nome>/      # um microsserviço por diretório, Clean Architecture internamente
│   ├── domain/           # regras de negócio puras
│   ├── application/      # casos de uso + ports
│   ├── infrastructure/   # persistência, adapters, filas
│   ├── interfaces/       # HTTP (FastAPI) e consumidores de fila
│   ├── core/             # config, logging, erros, DI
│   ├── migrations/       # Alembic
│   └── tests/
├── frontend/             # SPA Angular
├── infra/                # docker, postgres/sqlite init, scripts, provisioning
├── docs/                 # arquitetura, ADRs, runbooks
├── docker-compose.yml
└── Makefile
```

## Princípios inegociáveis

1. **Nenhum microsserviço importa código de outro.** Exceção única: `shared/contracts/` — contratos de dados puros
   (Pydantic models / DTOs de evento), sem lógica e sem dependência de infra.
2. **Nenhum microsserviço acessa o banco de outro.** Um banco/volume por serviço; no worker, **um banco por CNPJ**.
3. **Comunicação entre serviços é por HTTP ou evento**, nunca por import de ORM model.
4. **Contrato antes da implementação.** Alterar contrato em `shared/contracts/` impacta todos os consumidores — exige
   versionamento (`v1`, `v2`) e atualização coordenada.
5. **O domínio não conhece a web, o banco nem a fila.** `domain/` não importa FastAPI, SQLAlchemy, Polars ou Redis.
6. **Processamento não-bloqueante.** Ingestão nunca bloqueia a API nem a leitura do que já foi processado; cada empresa
   concluída é liberada imediatamente para o dashboard.
7. **Uma empresa quebrada não derruba as outras 399.**

## Índice de regras

| Preciso de… | Vá para |
|---|---|
| Onde o código mora, isolamento, contratos, SSE | `01-arquitetura-microservicos.md` |
| Regras fiscais: CIAP, SPED, XML, 1/48 | `02-dominio-ciap-sped.md` |
| Linguagem, tipagem, lint, logs, git, convenções | `03-convencoes-gerais.md` |
| Tabelas, filas, lock por CNPJ, performance | `04-dados-processamento.md` |
| Estruturar classe/camada | `05-arquitetura-limpa.md` |
| Escrever/ler código | `06-codigo-limpo.md` |
| Escrever Angular | `07-frontend-angular.md` |
| Auth, RBAC, escopo por CNPJ | `08-seguranca-rbac.md` |
| Testes e CI | `09-testes-qualidade.md` |
| Deploy, logs, métricas | `10-observabilidade-devops.md` |

## Skills disponíveis

| Skill | Quando usar |
|---|---|
| `engenheiro` | Desenhar contratos, fronteiras, fluxos assíncronos e modelos de domínio **antes** de implementar |
| `implementador` | Escrever o código Python/FastAPI a partir da especificação, com foco em performance e memória |
| `corretor` | Diagnosticar bugs fiscais, divergências de cálculo, regressões e gargalos de concorrência |
| `frontend` | Construir a interface Angular com as melhores práticas oficiais e UX de progresso em tempo real |
