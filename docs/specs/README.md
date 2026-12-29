# Specs do Credito-CIAP

Cada spec descreve **o que** será construído, **qual a fronteira entre
microsserviços**, **quais regras fiscais** se aplicam e **quais critérios
de aceite** precisam ser satisfeitos.

> Use a skill **`engenheiro`** (`/skill engenheiro`) antes de escrever qualquer
> código de uma spec. A skill lembra as regras de Clean Architecture e a
> ordem **contrato → domínio → caso de uso → adapter**.

## Ordem de execução

| # | Spec | Depende de | Marco |
|---|---|---|---|
| 01 | [Ingestion Service](./01-ingestion-service.md) | — | M1 — Ingestão funcional |
| 02 | [SPED Service](./02-sped-service.md) | 01 | M1 |
| 03 | [XML Service](./03-xml-service.md) | 01 | M1 |
| 04 | [Matching Service](./04-matching-service.md) | 02, 03 | M2 — Cruzamento detecta |
| 05 | [Credit Service](./05-credit-service.md) | 02 | M3 — CIAP apurado |
| 06 | [Analytics Service](./06-analytics-service.md) | 04, 05, 07 | M5 — Dashboard reativo |
| 07 | [Worker Orquestrador](./07-worker-orchestrator.md) | 02, 03, 04, 05 | M4 — Worker orquestra |

Plano consolidado e dependências: [`docs/plan/ROADMAP.md`](../plan/ROADMAP.md).
