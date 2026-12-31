---
paths: ["frontend/src/app/features/**"]
---

# Regras de telas (front)

Valem para as telas do dashboard Angular. Não contrariam `.opencode/rules/07-frontend-angular.md`: aqui estão só as
convenções que **não se descobrem lendo um componente isolado**.

## 1. Onde uma tela mora

- Uma tela = uma pasta em `frontend/src/app/features/<feature>/`.
- Dentro: `<feature>.component.ts` (a tela) e `<feature>.routes.ts` (rota lazy com `loadComponent`).
- `features/` **não importa** `features/` diretamente: comunicação por `core/services` ou pelo roteamento.
- `core/api/api.service.ts` é o **único** lugar que fala HTTP. `core/models/modelos.ts` é o único lugar com o tipo
  da tela. Nenhum `fetch`/`HttpClient` dentro do componente.

## 2. Listagem separada do cadastro

- A **listagem** é o componente principal da feature e ocupa a tela inteira.
- O **cadastro/edição** é um **modal** sobre a listagem: um componente de diálogo em
  `frontend/src/app/shared/components/`, aberto por signal (`modalAberto`), não por rota nova.
- Listagem e cadastro são componentes **separados**. O componente de listagem não contém o formulário, e o
  componente de modal não faz consulta de lista.
- O botão "nova empresa" da listagem **só** abre o modal. Não valida, não calcula, não monta payload de regra.
- Estado do modal fica no componente de listagem (ou em `core/state` se precisar sobreviver à navegação), com
  `signal()` — nunca em variável de módulo.

## 3. Botão não carrega regra de negócio

Proibido colocar regra de negócio nova dentro de handler de evento (`(click)`, `(submit)`, `onXxx()`).

O que o botão pode fazer:

- abrir/fechar o modal;
- ler um signal e disparar uma chamada já existente em `core/api/api.service.ts`;
- limpar o formulário.

O que o botão **não** pode fazer:

- calcular saldo, parcela, índice de participação, percentual ou qualquer taxa;
- decidir se um documento fiscal "é imobilizado" ou se um crédito pode ser apropriado;
- validar regra fiscal (competência, regime, UF) com `if` no template;
- montar DTO com regra embutida (campo calculado na mão).

Regra fiscal mora no **backend**, em `services/<servico>/domain/` (ver `.opencode/rules/02-dominio-ciap-sped.md`).
A tela exibe o que o backend devolveu; se a tela precisa de um cálculo, esse cálculo é um campo do contrato em
`shared/contracts/`, não uma expressão no template.

Validação **de forma** (campo obrigatório, formato de CNPJ, data) pode ficar no formulário — é UX, não regra fiscal.

## 4. Other Angular rules that apply here

- `standalone: true` + `ChangeDetectionStrategy.OnPush` em todo componente.
- `signal()` para estado local, `computed()` para estado derivado; `@if` / `@for` (com `track`) / `@switch` / `@defer`.
- Sem `any` na fronteira HTTP; sem `innerHTML` sem sanitização.
- Sem `localStorage` para token; sessão via `core/services/sessao.service.ts`.
