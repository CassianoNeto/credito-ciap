# Plano de Execução — Credito-CIAP

Visão geral das **specs**, suas dependências e a ordem de execução recomendada.
O estado já entregue (infraestrutura, gateway, auth, companies, worker skeleton,
frontend e CI) está na tabela de "Concluído".

---

## 1. Estado atual (concluído)

| Camada | Componente | Testes | Notas |
|---|---|---|---|
| Contratos | `shared/contracts` (PEP 561) | — | `py.typed`, enums em `StrEnum`, sem `Any` |
| API | `api-gateway` (JWT, RBAC, escopo, SSE) | 19 ✅ | Clean Architecture; porta `ProxyDestino` |
| API | `auth-service` (argon2id, OIDC) | 6 ✅ | JWT HS256, JSON + form, OIDC discovery |
| API | `companies-service` (CNPJ/regime/escopo) | 17 ✅ | Referência de Clean Architecture |
| Worker | `processing-worker` (lock/estado/SSE) | 12 ✅ | Máquina de estados, `ExecutorEtapaVazio` |
| API | `ingestion-service` (upload → MinIO → fila) | ✅ | Upload multipart + CLI de diretório |
| API | `sped-service` (parser Bloco G → SQLite por CNPJ) | 57 ✅ | 5 camadas; cobertura 94%; `POST /api/v1/sped/arquivos/{id}/processar` + `GET /api/v1/sped/{cnpj}/bens` |
| API | `credit-service` (CIAP 1/48, estorno, limite do Presumido) | 40 ✅ | Cobertura 97%; `POST /api/v1/credito/{cnpj}/apurar` + saldo/parcelas/extrato |
| Frontend | Angular 18 (signals, SSE, lazy) | build/eslint ✅ | Login → dashboard navegável |
| Infra | Compose (14 serviços, Redis, MinIO) | — | Validado o YAML |
| CI | GitHub Actions (lint/types/teste/build) | — | matrix por serviço |
| DX | `.opencode/` V2 (rules, skills, plugins) | tsc ✅ | `py.typed`, plugins em diretórios |

---

## 2. Roadmap de specs pendentes

As specs estão em [`docs/specs/`](./specs/). A ordem abaixo é a **dependência
topológica** (não necessariamente cronológica): cada linha depende das
anteriores.

```
       ┌─────────────────────┐
       │  01-ingestion       │  ← upload SPED/XML → MinIO + fila Redis
       └──────────┬──────────┘
                  │
       ┌──────────▼──────────┐
       │  02-sped            │  ← parser do Bloco G (0000/0300/0305/G110/G125/G130/G140/C100/C170)
       └──────────┬──────────┘
                  │
       ┌──────────▼──────────┐
       │  03-xml             │  ← parser NF-e/NFS-e/CT-e (infNFe, nfeProc)
       └──────────┬──────────┘
                  │
       ┌──────────▼──────────┐
       │  04-matching        │  ← cruzamento SPED × XML → DivergenciaImobilizado
       └──────────┬──────────┘
                  │
       ┌──────────▼──────────┐
       │  05-credit          │  ← CIAP 1..48, estorno, limite do Presumido
       └──────────┬──────────┘
                  │
       ┌──────────▼──────────┐
       │  07-worker-orquestrador │ ← substituir ExecutorEtapaVazio por chamadas HTTP
       └──────────┬──────────┘
                  │
       ┌──────────▼──────────┐
       │  06-analytics       │  ← projeções + SSE consumido pelo dashboard
       └─────────────────────┘
```

### 2.1 Paralelização

- **Bloco A (em paralelo)**: 01 (ingestion), 02 (sped), 03 (xml).
- **Bloco B (sequencial, depende de A)**: 04 (matching) → 05 (credit).
- **Bloco C (sequencial, depende de B)**: 07 (orquestrador) → 06 (analytics).

### 2.2 Melhorias transversais (podem entrar em qualquer ponto)

| Item | Justificativa | Esforço |
|---|---|---|
| Alembic em `auth-service` e `companies-service` | `Base.metadata.create_all` no startup é aceitável para o MVP, mas não versiona schema | 1 dia |
| Migração SQLite → Postgres no `docker-compose.dev.yml` opcional | Validar a fronteira `Repository` antes de precisar | 2 dias |
| Geração de carga sintética de 60 competências × 400 empresas | Validar volume real e dashboards em condições | 2 dias |
| Publicar imagens no GHCR a partir do CI | `docker compose pull` em vez de build | 0.5 dia |

---

## 3. Critérios de aceite por spec

Cada spec tem seu próprio bloco "Critérios de aceite" — o resumo abaixo é o
**invariante** que toda spec precisa garantir:

- **Regra fiscal**: nunca `float`; `Decimal` com 2 casas, `ROUND_HALF_UP`.
- **Parser**: rejeita registro/código desconhecido em vez de ignorar.
- **Parâmetros**: versionados com vigência e `fundamento_legal`; ausência é
  erro explícito (`ParametroTributarioNaoEncontrado`), nunca `0` silencioso.
- **Lock por CNPJ**: cada serviço escreve em seu próprio banco (um arquivo
  por CNPJ no worker). Nunca escrita concorrente no mesmo arquivo SQLite.
- **RBAC**: cabeçalho de identidade (`X-User-Id`, `X-User-Roles`, `X-User-Scope`)
  validado em todo endpoint novo; escopo aplicado **no SQL** (não como
  filtro posterior).
- **Testes**: cobertura ≥ 80% em `domain/` e `application/`; mypy strict,
  ruff clean, pytest verde; CI obrigatória.
- **Sem import cruzado** entre microsserviços — apenas `shared/contracts/`.

---

## 4. Marcos de entrega sugeridos

| Marco | Conteúdo | Quando |
|---|---|---|
| **M1 — Ingestão funcional** | Specs 01, 02, 03 | upload → fila → parsers gravam nos bancos por CNPJ |
| ↳ *Spec 01 (ingestion)* | ✅ upload → MinIO → `JobIngestao` na fila | concluído |
| ↳ *Spec 02 (sped)* | ✅ parser Bloco G → SQLite por CNPJ + API HTTP | concluído (57 testes, cobertura 94%) |
| ↳ *Spec 03 (xml)* | ⏳ parser NF-e/NFS-e/CT-e | pendente |
| **M2 — Cruzamento detecta** | Spec 04 | `DivergenciaImobilizado` aparece na resposta de `matching-service` |
| **M3 — CIAP apurado** | Spec 05 | saldos e parcelas calculados, com regra do Presumido |
| ↳ *Spec 05 (credit)* | ✅ rateio 1/48, estorno proporcional, limite do Presumido sinalizado | concluído (40 testes, cobertura 97%) — **catálogo de limites do Presumido ainda vazio**: apurar empresa do Presumido devolve `PARAMETRO_TRIBUTARIO_NAO_ENCONTRADO` até o limite vigente de cada UF ser cadastrado |
| **M4 — Worker orquestra** | Spec 07 | `ExecutorEtapaVazio` substituído por chamadas HTTP aos serviços |
| **M5 — Dashboard reativo** | Spec 06 | `analytics-service` consome Pub/Sub, expõe SSE, dashboard navega |

---

## 5. Riscos e decisões pendentes

| Risco | Mitigação |
|---|---|
| Volume (400 empresas × 60 meses × XMLs) pode estourar o RSS do worker | `WORKER_CONCORRENCIA=8` e lock por CNPJ mitigam; medir antes de aumentar |
| Parser SPED precisa cobrir variações de layout entre UFs e regimes | Começar pelo layout "geral" (EFD ICMS/IPI); cobrir exceções após carga real |
| Revogação de JWT in-memory só funciona em uma instância | Documentado como best-effort; quando houver mais de uma instância, mover para Redis denylist (PR futuro) |
| `docker compose` precisa de Docker na máquina do contribuidor | CI faz build das imagens; o dev pode rodar serviços individualmente sem `up` |
