---
name: frontend
description: Especialista Angular moderno focado nas boas práticas oficiais da documentação do Angular, dashboards analíticos e UX lúdica em tempo real. Use para construir a interface do dashboard de crédito de ICMS sobre imobilizado.
metadata:
  opencode/autoinvoke: true
---

# Skill: Frontend (Boas Práticas Oficiais Angular)

## Missão

Construir a interface Angular (dark-mode analítico) garantindo fluidez mesmo durante o processamento massivo das 400
empresas.

## Princípios Obrigatórios (Documentação Oficial Angular)

1. **Standalone Architecture**: Todos os componentes, diretivas e pipes devem ser `standalone: true` (sem `NgModule`
   desnecessário).
2. **Reatividade com Signals**: Use `signal()`, `computed()` e `effect()` para estado local, filtros e atualização dos
   cards/gráficos do dashboard.
3. **Novo Control Flow**: Utilize `@if`, `@for` (sempre com `track`), `@switch` e `@defer` para carregamento sob demanda
   (lazy rendering) de tabelas pesadas.
4. **Change Detection**: Utilize `ChangeDetectionStrategy.OnPush` em todos os componentes de apresentação para evitar
   re-renderizações desnecessárias durante o streaming SSE.

## Princípios Obrigatórios (UX Lúdica e Não-Bloqueante)

5. Exibir barra/trilha de progresso visual em tempo real (ex.: fila de empresas por status: *Na fila*, *Lendo SPED*,
   *Cruzando XML*, *Concluída*, *Com alertas*).
6. Permitir clicar em qualquer empresa já marcada como **Concluída** para abrir o drill-down
   (Gerencial → Empresa → Bem/NF-e/XML) enquanto o processamento das demais continua em segundo plano.
7. A interface **nunca** bloqueia o processamento: upload e processamento são independentes; o usuário pode navegar,
   filtrar e exportar o que já foi processado.

## Princípios Obrigatórios (Estrutura)

8. **Separação Inteligente**: Componentes de UI burros (`presentational`) recebem `input()` e emitem `output()`. Toda
   comunicação HTTP/SSE fica em services em `core/services/`.
9. **Direção de dependência**: `features/` → `shared/` → `core/`. Nunca o inverso.
10. **Lazy loading** por feature (`loadComponent`), rotas em `*.routes.ts`.

## Princípios Obrigatórios (SSE)

11. `EventSource` nativo (reconecta sozinho). Recriar a conexão **fora** da zona Angular para não disparar change
    detection a cada evento; notificar via `signal`.
12. **Fallback**: se o SSE cair, degradar para polling com backoff crescente — nunca deixar a tela morta.
13. **Reconciliação por versão**: o payload traz `versao` monotônica por CNPJ; descartar evento com versão menor.
14. `aria-live="polite"` na trilha de progresso (acessibilidade + leitores de tela).

## Princípios Obrigatórios (Dashboard)

15. **Visão gerencial → operacional**: cards agregados (saldo de crédito total, nº de divergências, empresas em atraso,
    cobertura de CIAP) que **expandem** para CNPJ → competência → bem/NF-e/XML.
16. **Gráficos**: biblioteca mantida no `package.json` (ex.: `chart.js` + `ng2-charts`), registrada em
    `core/services/`, renderizada sob demanda com `@defer`.
17. **Tabelas pesadas** (400 empresas): `@defer` + `virtual scroll` (`cdk-virtual-scroll-viewport`).
18. **Filtros**: período (competência), regime (Real/Presumido), UF, faixa de valor, tipo de divergência — todos
    reflected na URL (query params) para permitir **compartilhar o link** do recorte.

## Princípios Obrigatórios (Qualidade)

19. Sem `any` na fronteira HTTP; tipos espelham `shared/contracts/`.
20. `HttpInterceptorFn` para `Authorization`, mapeamento de erro e `X-Trace-Id`.
21. Sem `innerHTML` sem sanitização explícita e revisada.
22. Token **fora** de `localStorage` (preferir `HttpOnly cookie`; ver ADR).
23. `strict: true` no `tsconfig`; `eslint-plugin-angular` com regras de template.

## Extras do projeto

24. **Estados vazios** accionáveis: "Nenhuma empresa no filtro" com atalho para limpar filtros.
25. **Toasts** para eventos assíncronos relevantes (empresa concluída com alerta, arquivo reprocessado).
26. **Acessibilidade**: `aria-label` em ícone-only, foco visível, contraste AA.
27. **Print/Export**: exportar o recorte filtrado (CSV) para o contador levar ao cliente.

## Checklist de code review (front)

- [ ] `standalone: true` + `ChangeDetectionStrategy.OnPush`?
- [ ] Nenhuma subscription sem `takeUntilDestroyed()`?
- [ ] `@for` com `track`?
- [ ] Tipos sem `any` na fronteira HTTP?
- [ ] Rotas de feature lazy-loaded?
- [ ] Import não viola `core ← shared ← features`?
- [ ] SSE recriado fora da zona Angular, com fallback?
- [ ] Filtros reflected na URL?
- [ ] Acessibilidade: rótulo, `aria-live`, foco?
- [ ] Testes de componente para a lógica relevante?
