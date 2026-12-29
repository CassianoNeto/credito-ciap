# Credito-CIAP

Controle do **crédito de ICMS sobre imobilizado** (CIAP) para a carteira de empresas de um
escritório de contabilidade — regimes **Real** e **Presumido**.

- **~400 empresas**, **5 anos** (60 competências) de SPED Fiscal por empresa + volume equivalente de XMLs de entrada.
- Objetivo primário: detectar **aquisições de imobilizado não escrituradas no SPED** (risco de perda de crédito).
- Objetivo secundário: apurar o crédito (saldo, rateio 1/48) e apresentar em **duas camadas**: visão gerencial → drill-down operacional.

---

## Arquitetura

Microsserviços, um por domínio, com **Clean Architecture** internamente e **isolamento total** de dados.

```
.
├── .opencode/            # rules, hooks, skills e config do OpenCode (agentes)
├── shared/contracts/     # contratos entre microsserviços (fonte única de verdade)
├── services/<nome>/      # um microsserviço por diretório
│   ├── domain/           # regras de negócio puras (sem FastAPI/SQL/Redis)
│   ├── application/      # casos de uso + ports
│   ├── infrastructure/   # persistência, adapters, filas
│   ├── interfaces/       # HTTP (FastAPI) e consumidores de fila
│   ├── core/             # config, logging, erros, DI
│   └── tests/
├── frontend/             # SPA Angular 18 (standalone, signals, control flow)
├── infra/                # docker, storage, scripts
├── docs/                 # arquitetura, ADRs, runbooks
├── docker-compose.yml
└── Makefile
```

| Serviço | Responsabilidade | Banco |
|---|---|---|
| `api-gateway` | JWT, RBAC, escopo por CNPJ, roteamento, SSE | — (stateless) |
| `auth-service` | JWT OIDC-compatível, papéis, carteira | `auth.sqlite` |
| `companies-service` | Cadastro das empresas (CNPJ, UF, regime) | `companies.sqlite` |
| `ingestion-service` | Upload SPED/XML → storage → fila | `ingestion.sqlite` |
| `processing-worker` | Worker assíncrono, **lock por CNPJ** | por CNPJ |
| `sped-service` | Parse do SPED Fiscal (Bloco G / CIAP) | por CNPJ |
| `xml-service` | Parse dos XMLs de entrada | por CNPJ |
| `matching-service` | Cruzamento SPED × XML → divergências | por CNPJ |
| `credit-service` | Apuração do CIAP (parcelas 1..48, estorno) | por CNPJ |
| `analytics-service` | Projeções gerenciais + stream SSE | `analytics.sqlite` |
| `notification-service` | Alertas | `notification.sqlite` |

### Decisões-chave

- **Banco por serviço** — SQLite em WAL. No worker, **um arquivo por CNPJ**: elimina contenção de escrita por construção.
- **Lock por CNPJ** (`SET lock:cnpj:{cnpj} NX PX`) — no máximo 1 job ativo por empresa; CNPJs distintos em paralelo.
- **Processamento não-bloqueante** — upload responde `202`; a fila processa; cada empresa concluída é liberada para o dashboard na hora.
- **Streaming SSE** — o worker publica no Redis Pub/Sub; o `analytics-service` repassa ao browser. Heartbeat a cada 15 s.
- **Contratos em `shared/contracts/`** — único compartilhamento entre serviços. Versionados (`v1`, `v2`).
- **Parâmetros tributários versionados** — percentual de crédito, limite de capitalização e limite de apropriação têm vigência e `fundamento_legal`. Nunca são constantes no código.

Detalhe: [`docs/architecture/`](docs/architecture/) · ADRs: [`docs/adr/`](docs/adr/)

---

## Stack

| Camada | Tecnologia |
|---|---|
| Frontend | Angular 18+ (standalone, signals, `@if`/`@for`, lazy loading) |
| Backend | Python 3.12+ · FastAPI · Pydantic v2 · SQLAlchemy 2 async · Polars |
| Banco | SQLite (WAL) por serviço · PostgreSQL como caminho de migração |
| Fila / lock / pub-sub | Redis 7 (Streams · Pub/Sub · `SET NX PX`) |
| Storage | MinIO (S3-compatible) — arquivos brutos |
| Orquestração | Docker Compose + Makefile |

---

## Como rodar

```bash
cp .env.example .env          # ajuste JWT_CHAVE e a senha do admin
make up                       # sobe o stack completo
make logs                     # acompanha os logs
```

- Gateway: <http://localhost:8080> · Frontend: <http://localhost:4200> · MinIO: <http://localhost:9001>

O `auth-service` cria o usuario administrador inicial a partir de `ADMIN_USUARIO` /
`ADMIN_SENHA` (apenas se o banco estiver vazio). Para obter um token:

```bash
curl -s http://localhost:8080/oauth/token \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"<senha do .env>"}'
```

O token devolvido (`access_token`) autentica **todas** as rotas do gateway; o
gateway propaga a identidade (`X-User-Id`, `X-User-Roles`, `X-User-Scope`) e
aplica o RBAC por perfil.

### Desenvolvimento local (sem Docker)

```bash
pip install -e shared/contracts -e "services/companies-service[dev]"
cd services/companies-service && uvicorn main:app --reload
```

### Testes

```bash
make check                    # ruff + mypy strict + pytest de todos os servicos
make test-local               # somente pytest
make frontend-lint            # eslint + prettier
make hooks-install            # instala o pre-commit em .git/hooks/
```

| Serviço | Testes | Lint | Tipos |
|---|---|---|---|
| `api-gateway` | 19 | ✅ | ✅ |
| `auth-service` | 6 | ✅ | ✅ |
| `companies-service` | 17 | ✅ | ✅ |
| `processing-worker` | 12 | ✅ | ✅ |

---

## Agentes (OpenCode)

O projeto traz regras, hooks e skills prontos em [`.opencode/`](.opencode/):

| Peça | O que faz |
|---|---|
| `rules/` | 11 documentos: arquitetura de microsserviços, domínio CIAP/SPED, convenções, dados, Clean Architecture, Clean Code, Angular, segurança, testes, observabilidade |
| `hooks/pre-commit.ps1` | ruff, mypy, pytest, eslint, prettier — bloqueia o commit se falhar |
| `hooks/post-edit-check.ps1` | checagem rápida (< 200 ms) do arquivo editado: arquitetura, Clean Code, Angular |
| `plugins/` | hooks do OpenCode: bloqueiam edição que viola a regra de dependência e injetam as regras fiscais no contexto do modelo |
| `skills/` | `engenheiro` (Clean Architecture + microsserviços), `implementador` (Clean Code + performance), `corretor` (QA fiscal + concorrência), `frontend` (Angular oficial + UX de progresso) |

---

## Roadmap

- [x] Estrutura de microsserviços + Clean Architecture
- [x] Contratos compartilhados (`shared/contracts/`)
- [x] `companies-service` end-to-end (referência de implementação)
- [x] `api-gateway` com JWT/RBAC/escopo por CNPJ (19 testes)
- [x] `auth-service` OIDC-compatível, argon2id, papéis e carteira (6 testes)
- [x] `processing-worker`: consumer Redis, lock por CNPJ, máquina de estados e publicação de progresso (12 testes)
- [x] Frontend Angular 18 (standalone, signals, SSE com fallback) — compila e passa no lint
- [x] Pipeline de CI (ruff, mypy strict, pytest, eslint, prettier, build das imagens)
- [ ] `ingestion-service`: upload SPED/XML → MinIO → fila
- [ ] `sped-service`: parser do Bloco G (`G110`, `G125`, `G130`, `G140`) e `C100`/`C170`
- [ ] `xml-service`: parser de NF-e/NFS-e/CT-e e detecção de bem de uso
- [ ] `matching-service`: heurística de imobilizado omitido (7 critérios versionados)
- [ ] `credit-service`: CIAP 1..48, estorno proporcional, limite do Presumido
- [ ] `analytics-service`: projeções gerenciais + SSE
- [ ] Carga sintética de 400 empresas × 60 competências
- [ ] Migração SQLite → PostgreSQL (ver `docs/adr/`)

---

## Aviso

Material de **engenharia**, não parecer fiscal. Regras tributárias mudam por UF e por legislação: todo parâmetro
é versionado com vigência e fundamento legal, e deve ser conferido contra a legislação vigente antes de ir a produção.
