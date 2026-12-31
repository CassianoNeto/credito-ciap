# Credito-CIAP — instruções do harness

## O que é
Controle do **crédito de ICMS sobre imobilizado (CIAP)** para a carteira (~400 empresas) de um escritório de
contabilidade (regimes Real e Presumido): 60 competências (5 anos) de SPED Fiscal + XMLs de entrada por empresa.
Objetivo: achar aquisição de imobilizado **não escriturada no SPED** e apurar o crédito (parcelas 1..48).
Microsserviços Python/FastAPI + SPA Angular 18 — **não é ERP legado**. Domínio, logs e UI em português.

## Mapa das pastas
- `frontend/src/app/` — SPA Angular 18: `core/` (api, auth, guards, interceptors, models, state, services) ·
  `shared/` (components, directives, pipes) · `features/` (auth, dashboard, companies, processing, analytics, matching).
  Tela = `features/<f>/<f>.component.ts` + `<f>.routes.ts` (lazy).
- `services/<nome>/` — microsserviço por domínio, Clean Architecture: `domain/` (regras puras) · `application/`
  (use cases + ports) · `infrastructure/` (persistência, adapters, filas) · `interfaces/` (HTTP, consumers) ·
  `core/` (config, DI, erros) · `tests/`.
- `shared/contracts/contracts/` — contratos (`common`, `empresas`, `credito`, `sped`, `xml`, `ingestao`, `analitica`,
  `eventos`); **único** compartilhamento entre serviços. `docs/specs/` — spec por serviço. `docs/adr/` — decisões.
- `.opencode/` — rules, agents, skills, hooks, plugins (os plugins **bloqueiam** edição que viola regra).

## Compilar / rodar
- Backend e infra: `make up`. Qualidade: `make check` (ruff + mypy strict + pytest) · `make lint` · `make typecheck` ·
  `make test-local` · `make ci`. Frontend: `make frontend-install` (npm ci) · `make frontend-build` ·
  `make frontend-lint` · `make frontend-test`; ou `cd frontend && npm run build`.
- `make` roda com `SHELL := powershell` (Windows). **Não existe `build.sh`.**
- Só 4 serviços têm código (`api-gateway`, `auth-service`, `companies-service`, `processing-worker`); os outros 8 são scaffold (`main.py` + `core/`).

## Onde mora cada regra
- Regra fiscal (1/48, Bloco G, heurística de imobilizado omitido): `.opencode/rules/02-dominio-ciap-sped.md`;
  contrato `shared/contracts/contracts/credito/ciap.py`; spec `docs/specs/05-credit-service.md`.
- **Total do crédito**: `SaldoCiapResponse.saldo_final` (`shared/contracts/contracts/credito/ciap.py:32`) e
  `VisaoGeralResponse.saldo_credito_total` (`shared/contracts/contracts/analitica/visao.py:30`). A apuração 1..48
  **não existe ainda**: `services/credit-service/` é scaffold; lar = `domain/services/` + `application/use_cases/`.
- Total de listagem (único total computado hoje): `PaginaResponse.total`
  (`shared/contracts/contracts/common/paginacao.py:41`), contado em `sqlalchemy_empresa_repository.py:105`.
- Telas: `.opencode/rules/telas.md` · encoding: `.opencode/rules/encoding.md` · arquitetura: `05-arquitetura-limpa.md`
  · Angular: `07-frontend-angular.md` · guardiões: `.opencode/hooks/guarda.py` (push só com "pode fazer o push")
  · regras ativas: `.opencode/opencode.jsonc`.

## Como investigar (obrigatório)
Pergunta ou levantamento sobre o sistema se responde delegando: NÃO leia código na janela principal. Chame no máximo 3 agentes `explorador` em paralelo, cada um com um assunto, e responda só com o que eles devolverem, sem conferir os arquivos. Para alterar código, leia só os arquivos que vai editar.
