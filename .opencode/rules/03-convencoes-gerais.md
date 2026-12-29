# Convenções Gerais do Projeto

## 1. Stack

- **Backend**: Python 3.12+, FastAPI, Pydantic v2, Polars (para leitura/cruzamento de alto volume), SQLite (WAL +
  Foreign Keys habilitadas).
- **Frontend**: Angular 18+ (Standalone Components, Signals, Control Flow `@if`/`@for`, RxJS apenas onde estritamente
  necessário para SSE/streams).
- **Infra**: Docker Compose + Makefile. Redis para fila/lock/pub-sub. MinIO (S3) para arquivos brutos.

## 2. Idioma

Código e identificadores em inglês ou português padronizado (preferir termos fiscais em português: `ciap`, `sped`,
`chave_nfe`, `competencia` para fidelidade ao domínio). Mensagens de UI e logs de negócio em Português (BR).

### Convenção adotada

| Camada | Idioma | Exemplo |
|---|---|---|
| Domínio / regras fiscais | **Português** (termos fiscais) | `CalcularParcelaCiapUseCase`, `DivergenciaImobilizado`, `chave_nfe` |
| Infraestrutura / adapters / genérico | **Inglês** | `SQLAlchemyCompanyRepository`, `RedisQueueAdapter` |
| Contratos HTTP (`shared/contracts`) | **Português** (alinhado ao domínio) | `EmpresaResponse`, `CriarEmpresaRequest` |
| Logs, mensagens de erro de negócio, UI | **Português (BR)** | "Crédito de ICMS não encontrado para a competência" |

> Não misture dentro do mesmo nível. Se o módulo é de domínio, tudo em português fiscal; se é infraestrutura,
> inglês. Exceção tolerada: nomes de campos de contrato podem seguir o termo fiscal exato (`chaveNfe`, `ncm`).

## 3. Performance (400 empresas × 60 meses)

Leitura de SPED em streaming linha a linha (nunca carregar arquivo inteiro em memória), inserção em lote (batch
insert) e SQLite com `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;`.

### Regras complementares

- **Parser iterativo**: `yield` por registro. Um SPED de 5 anos tem centenas de MB — jamais `read()` inteiro.
- **Batch insert**: agrupar N registros (1.000–5.000) e inserir de uma vez. Em SQLite: `executemany` /
  `INSERT ... ON CONFLICT DO UPDATE` dentro de **uma** transação.
- **Cross-file**: processar `G130`/`G140` e `C100`/`C170` em **streaming conjunto**, mantendo apenas o índice
  `chave_nfe → (num_item, ncm, valor)` em memória (structure of arrays, via Polars quando o volume justificar).
- **Nunca** materializar lista de todos os XMLs do período. Processar por **lote** (janela de N arquivos) e descartar.
- **ÍNDICES**: `PRAGMA` de performance + índices em `(cnpj, competencia)`, `(chave_nfe, num_item)`,
  `(chave_nfe)`. Use `EXPLAIN QUERY PLAN` antes de otimizar.
- **Polars** para o cruzamento em memória: `scan_csv`/lazy + `join` evita carregar tudo.
- **Limite de memória**: o worker não pode passar de ~1,5 GB RSS. Monitorar com métricas de container.
- **Time-box por arquivo**: se o parsing de um arquivo exceder o limite, marcar erro com diagnóstico — não travar o
  processamento das outras empresas.

## 4. Nomenclatura

- Funções e métodos: `verbo_substantivo` em `snake_case`. `calcular_credito`, `processar_arquivo`.
- Classes: `PascalCase`. Entidades de domínio em português; infra em inglês.
- Booleanos: prefixo `is_`, `has_`, `should_`, `can_`.
- Constantes: `UPPER_SNAKE_CASE`, centralizadas no módulo `constants.py` do pacote — nunca duplicadas.
- Value objects e DTOs: substantivo descritivo, sem abreviação: `chave_nfe`, `competencia`, `divergencia`.
- Nomes de arquivo Python: `snake_case.py`. Angular: `kebab-case.ts`.

## 5. Tipagem

- Type hints **obrigatórios** em todas as assinaturas públicas. `-> None` explícito.
- Valores monetários, percentuais e índices: **`Decimal`**. **Nunca `float`** — erro de ponto flutuante em cálculo
  fiscal é inaceitável.
- `Iterator[...]` / `Generator[...]` para funções de streaming.
- `Any` é proibido na fronteira do domínio e dos contratos. Use `object` + narrowing ou tipagem explícita.
- `from __future__ import annotations` nos módulos com hints circulares.

## 6. Formatação e Lint

- **ruff** (`line-length = 100`) para lint + formatação. **ruff format** é o formatador oficial.
- `ruff check --fix` + `isort` para imports. **black** NÃO (conflita com ruff format).
- **mypy** (ou pyright) em modo estrito sobre `domain/` e `application/`.
- **pytest** para testes. Cobertura: 80% em `domain/` e `application/`.
- **pre-commit** com `ruff`, `mypy`, `pytest` — ver `.opencode/hooks/pre-commit.ps1`.
- Frontend: **ESLint** (`eslint-plugin-angular` + `@typescript-eslint`) + **Prettier**. `npm ci` no CI.

## 7. Log e Erros

- `logging` estruturado. Nunca `print()`.
- Log de negócio em **português**, com contexto: `extra={"cnpj": ..., "competencia": ..., "arquivo_id": ...}`.
- Níveis: `DEBUG` (detalhe técnico), `INFO` (evento de negócio: arquivo ingerido, empresa concluída), `WARNING`
  (divergência, retry), `ERROR` (falha com causa), `CRITICAL` (serviço fora do ar).
- **Nunca** logar o conteúdo integral de XML/SPED (dados fiscais do cliente, volume enorme). Logar identificadores:
  chave, valor, competência.
- **Nunca** `except Exception: pass`. Sempre: exceção específica, `logger.exception(...)`, e tradução para erro de
  domínio quando aplicável.
- Erros de domínio (`domain/exceptions/`) → HTTP via handler global, com `code` estável no payload.
- **Nunca** expor traceback ou erro interno de banco na resposta HTTP.

## 8. Código Limpo (resumo operacional)

- Uma função faz **uma** coisa. Acima de ~30 linhas → extraia.
- Guard clauses e early return sobre `else` aninhado. Máximo 3 níveis de indentação.
- Nomes_SIGNIFICATIVOS: `extrair_registro_g125` > `proc_g`.
- Comentários explicam o **porquê**, nunca o **o quê**. TODO sempre com ticket.
- **DRY sem YAGNI**: sem abstrações prematuras, sem duplicação.
- Estruturas de dados: `dataclass(frozen=True)` > dicionário; `Enum` > string mágica.
- Dependência externa (Relógio, Id Generator, Http client) via **port** — para teste determinístico.

## 9. Testes

- Nomes no formato `test_deve_<comportamento>_<resultado>`. Ex.:
  `test_deve_estornar_proporcionalmente_ao_indice_de_participacao`.
- **AAA** com linha em branco entre Arrange / Act / Assert.
- Arrange longo → **builder** em `tests/factories/`.
- Teste de domínio: sem banco, sem rede — use fakes em memória das ports.
- Teste de integração: Postgres/SQLite real em container, não mock.
- Todo bug corrigido ganha **teste de regressão** (ver skill `corretor`).

## 10. Git

- **Conventional Commits**: `feat(credit-service): apura saldo por competência`. Escopo = nome do serviço.
- Um commit = uma mudança coerente. Não misture refactor e feature.
- Branch: `feat/<ticket>-<slug>`, `fix/<ticket>-<slug>`.
- **Nunca** commitar: `.env`, dumps de banco, arquivos de cliente (SPED/XML), segredos, `node_modules`, `.venv`.
- `.gitignore` deve cobrir `/data/`, `*.sqlite*`, `/frontend/dist/`, `__pycache__/`, `.pytest_cache/`.

## 11. Segurança

- Segredo **só** via variável de ambiente. `.env.example` versionado com placeholders.
- JWT assinado com chave **por ambiente**; em produção, chave em secret manager, nunca no repositório.
- Hash de senha: **argon2id** (argon2-cffi). Nunca MD5/SHA1.
- Autorização **no backend**, sempre. Ocultar botão no front é UX, não segurança.
- Escopo por CNPJ/carteira aplicado **no serviço de dados**, não só no gateway (defesa em profundidade).
- Sanitização de toda entrada. SQL sempre parametrizado. Nada de f-string com SQL.

## 12. Contratos entre camadas (resumo)

```
interfaces/  ──▶  application/  ──▶  domain/
     │                 │  ▲
     │                 │  └── implements (ports)
     └──▶ infrastructure/
```

- `domain/` não importa FastAPI, SQLAlchemy, Polars, Redis, boto3, `datetime.now()`.
- `application/` não importa SQLAlchemy nem FastAPI. Só `domain` + `ports`.
- `infrastructure/` implementa as `ports` e traduz entidade ↔ ORM.
- `interfaces/` só traduz HTTP ↔ caso de uso. Sem regra de negócio.
- Composição (DI) acontece **na borda**: `core/container.py` / `main.py`.

## 13. Documentação

- **Docstring** em toda entidade, value object, caso de uso e port: o quê, para quê, pré-condições.
- **README.md** por serviço: o que faz, como rodar, variáveis de ambiente, endpoints, testes.
- **ADR** (`docs/adr/`) para decisão arquitetural relevante: contexto, decisão, consequências.
- Comentário de código é para o **porquê**. Explicação de **como** fica na docstring ou no ADR.
