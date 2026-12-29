# 06 — Frontend Angular

Referência: **documentação oficial do Angular** (angular.dev) — standalone components, signals, `inject()`,NgRx ou
serviços com estado, performance, segurança.

## Versão e setup

- **Angular 18+**, **standalone components** (sem `NgModule` para novo código), **signals** para estado.
- **Strict mode** em `tsconfig.json`: `strict: true`, `noImplicitOverride`, `noPropertyAccessFromIndexSignature`,
  `noImplicitReturns`, `noFallthroughCasesInSwitch`.
- **ESLint** com `eslint-plugin-angular` (regras `angular-eslint/template/*`) + `@typescript-eslint`.
- **Prettier** para formatação. Sem espaços duplicados em templates, aspas simples.
- `npm ci` em CI (nunca `npm install`).

## Estrutura de pastas

```
frontend/src/app/
├── core/                  # singletons: auth, api client, config, guards, interceptors
│   ├── api/               # serviços HTTP tipados (por recurso)
│   ├── auth/              # token store, session, roles
│   ├── config/            # injeção de configuração (environment)
│   ├── guards/            # functional guards
│   ├── interceptors/      # auth header, error mapping, loading
│   ├── models/            # tipos compartilhados do front
│   └── services/          # serviços globais sem estado
├── shared/                # componentes/diretivas/pipes reutilizáveis (sem dependência de feature)
│   ├── components/
│   ├── directives/
│   └── pipes/
├── features/              # lazy-loaded por rota
│   ├── auth/
│   ├── dashboard/         # visão gerencial
│   ├── processing/        # painel de processamento + SSE
│   ├── companies/         # cadastro de empresas
│   ├── analytics/         # drill-down operacional
│   └── matching/          # divergências detectadas
└── environments/          # environment.ts / environment.development.ts
```

**Regra de dependência (front):**

```
features/  ──▶  shared/  ──▶  core/
    │            │            │
    └────────────┴────────────┘
             (nunca o inverso)
```

- `core/` **não importa** de `features/`.
- `shared/` **não importa** de `features/`.
- `features/` **não importam** umas das outras diretamente — comunicação por `core/services` ou pelo roteamento.

## Standalone e Signals

- Todo componente novo é `standalone: true` com `imports: [...]` explícito.
- **Não** use `ChangeDetectionStrategy.OnPush`? → **Use.** É obrigatório: `changeDetection: ChangeDetectionStrategy.OnPush`.
- Estado local → `signal()`. Estado derivado → `computed()`. Efeito → `effect()` (com cuidado: `effect` não deve
  escrever em signals — use `untracked` ou compute).
- Estado global (sessão, preferências) → `core/state` com `providedIn: 'root'`.
- `@Input()`/`@Output()` são aceitáveis em componentes de apresentação; para estado, prefira `input()`/`output()`
  (signal-based inputs, Angular 17.1+).
- `ngOnInit` só para inicialização imperativa; prefira `constructor`/`effect`.

```typescript
@Component({
  selector: 'app-processing-progress',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @for (empresa of progresso(); track empresa.cnpj) {
      <app-progress-card [empresa]="empresa" />
    }
  `,
})
export class ProcessingProgressComponent {
  readonly progresso = input.required<ProgressoEmpresa[]>();
  readonly selecionado = output<string>();
}
```

## Roteamento

- **Lazy loading** por feature: `loadComponent: () => import('./features/dashboard/dashboard.routes').then(m => m.routes)`.
- Rotas de feature agrupadas em `*.routes.ts` exportando `Routes`.
- `withComponentInputBinding()` para bind de param de rota direto no input do componente.
- Guarda de rota para auth (`canActivateFn` funcional, não classe).
- `title` em cada rota para o documento.
- **Sem wildcard silencioso**: rota `**` redireciona para `/dashboard` (ou `/login` se não autenticado).

## Estado assíncrono

- **Signals** com `HttpClient` + `toSignal`, ou `resource()` quando disponível, ou `RxJS` para fluxos temporais.
- **Não** subscriptions manuais sem `takeUntilDestroyed()`.
- `async` pipe é aceitável, mas prefira signals para dados que alimentam `computed`.
- Erros: tratar no `catchError` do stream e expor via signal `error` — nunca `console.error` engolido.

## HTTP / API

- Um serviço tipado por recurso em `core/api/`: `CompaniesApi`, `ProcessingApi`, `AnalyticsApi`.
- Tipos de request/response alinhados ao backend (`shared/contracts` → espelho em `core/models`).
- `HttpInterceptorFn` para: (1) injetar `Authorization: Bearer`, (2) mapear erro HTTP → `ApiError` tipado,
  (3) emitir estado de loading, (4) correlacionar `X-Trace-Id`.
- `withInterceptors([...])` no `provideHttpClient`.
- **Nunca** deixar `any` na fronteira da API.

## SSE (progresso em tempo real)

- `EventSource` nativo para SSE (não `HttpClient` — o `EventSource` reconecta sozinho).
- Recriar a conexão em `ngZone.runOutsideAngular` para evitar change detection storm; usar `signal` para notificar.
- Heartbeat do backend (comentário `: ping`) para manter encouraged a conexão viva atrás de proxy.
- Fallback: se SSE cair, degradar para polling com `timer` + `switchMap` e intervalo crescente (backoff).
- Ao desmontar o componente, `close()` a `EventSource`.

## Segurança

- **Nunca** armazenar token em `localStorage` sem avaliar XSS. Preferir `sessionStorage` + `HttpOnly cookie`, ou
  memória + refresh token. (Decisão a registrar em ADR.)
- **Nunca** usar `innerHTML` com dado do servidor → `DomSanitizer.bypassSecurityTrustHtml` é proibido sem justificativa
  forte e revisão.
- Roteamento por papel: `canActivateFn` verifica `roles` do token; o front **oculta** ações não permitidas, mas a
  **autorização real é no backend**.
- Sem segredos no bundle do front. `environment.ts` só tem URLs públicas.

## Performance

- `@defer (on viewport)` para listas pesadas do dashboard.
- `@for` **com `track`** sempre — `track item.id`.
- `ChangeDetectionStrategy.OnPush` obrigatório.
- `NgOptimizedImage` para imagens.
- Evitar pipe `async` aninhado; computar uma vez.
- `virtual scroll` (`cdk-virtual-scroll-viewport`) para listas com centenas de itens (400 empresas).
- Budget do bundle (budgets em `angular.json`) — falhar o build se estourar.

## Acessibilidade

- HTML semântico; `<button>` para ação, `<a>` para navegação.
- `aria-label` em ícone-only; `aria-live="polite"` para o progresso do processamento.
- Navegação por teclado funcional; `focus` visível.
- Contraste mínimo AA.

## Testes

- **Testes de componente** com `TestBed` + signals. Sem `fixture.debugElement.querySelector` — use `By.directive`.
- Testes de serviço com `HttpTestingController` (nunca mockear `HttpClient` manualmente).
- E2E com **Playwright** (não Protractor, descontinuado).
- Cobertura mínima: 80% em `domain`/`application` do backend; 70% no front.

## Formulários

- **Reactive forms** para formulários com lógica. `ngModel` apenas em campos isolados.
- Validação de formato no front (UX) **e** no back (autoridade). O front valida o que o usuário vê; o back valida tudo.
- `FormGroup` tipado com `NonNullableFormBuilder` para evitar `null` implícito.

## Estado global

- Se o estado for compartilhado entre features e sobreviver a navegação → `core/state` com `providedIn: 'root'`.
- Preferir **sinal + store mínimo** aRxJS BehaviorSubject. RxJS é para fluxos temporais (SSE, debounce, retry).
- Persistência em `localStorage` apenas para preferências de UI, com **versionamento da chave** (`pref:v1:...`).

## Checklist de code review (front)

- [ ] `standalone: true` + `ChangeDetectionStrategy.OnPush`?
- [ ] Nenhuma subscription sem `takeUntilDestroyed`?
- [ ] `@for` com `track`?
- [ ] Tipos sem `any` na fronteira HTTP?
- [ ] Rotas de feature lazy-loaded?
- [ ] Import não viola a direção de dependência (`core` ← `shared` ← `features`)?
- [ ] Acessibilidade: rótulo, `aria-live`, foco?
- [ ] Testes de componente presentes para lógica relevante?
