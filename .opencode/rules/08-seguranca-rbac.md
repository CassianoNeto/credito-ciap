# 08 — Segurança, Autenticação e RBAC

## Decisão do MVP

- **JWT/OIDC-compatível centralizado no `api-gateway`**. Sem Keycloak no MVP (peso de memória em Docker Compose).
- **Adapter para IdP externo**: a verificação de token e a emissão de credencial ficam atrás de interfaces, para plugar
  Keycloak/OIDC depois **sem alterar os microsserviços de domínio**.
- **RBAC por perfil** + **escopo por CNPJ/carteira de clientes**.

## Onde vive o quê

```
api-gateway
  ├── valida assinatura/expiração do JWT   (adapter: ValidadorToken)
  ├── injeta identidade nos headers        (X-User-Id, X-User-Roles, X-User-Scope)
  └── roteia para os microsserviços

auth-service
  ├── POST /oauth/token      -> emite access token (+ refresh)
  ├── POST /oauth/refresh    -> rotaciona refresh token
  ├── GET  /oauth/jwks       -> chave pública (compatível com OIDC)
  ├── GET  /.well-known/openid-configuration -> discovery (compatível com OIDC)
  └── CRUD /usuarios, /papeis, /escopos
```

> **"OIDC-compatível"** significa: os endpoints de discovery e JWKS existem e o formato de token segue o padrão
> (iss, sub, aud, exp, iat, jti, scope, roles). Isso permite trocar o `auth-service` por Keycloak sem tocar no
> gateway nem no front.

## Claims do token

```json
{
  "iss": "http://localhost:8080/auth-service",
  "sub": "uuid-do-usuario",
  "aud": ["credito-ciap"],
  "exp": 1767225600,
  "iat": 1767139200,
  "jti": "uuid-unico",
  "scope": "empresas:read empresas:write processamento:read",
  "roles": ["CONTADOR"],
  "carteira": ["12345678000199", "87654321000100"]
}
```

- `roles` → **papel** (perfil): `ADMIN`, `CONTADOR`, `ANALISTA`, `AUDITOR`.
- `scope` → **permissão fina** por recurso e ação.
- `carteira` → **escopo por CNPJ**: lista de empresas que o usuário pode acessar.

## RBAC — matriz

| Papel | empresas | processamento | crédito | divergências | usuários |
|---|---|---|---|---|---|
| `ADMIN` | CRUD | controle total | total | total | CRUD |
| `CONTADOR` | leitura da carteira | leitura da carteira | leitura+análise da carteira | leitura da carteira | — |
| `ANALISTA` | leitura da carteira | leitura da carteira | leitura+análise | leitura | — |
| `AUDITOR` | leitura (log) | leitura (log) | leitura (log) | leitura | — |

> Regras em `shared/contracts/common/` ou em tabela `auth.papeis_permissoes` — **não** hardcoded no gateway.

## Escopo por CNPJ — defesa em profundidade

O gateway filtra, mas **o serviço de dados também filtra**. Se alguém chamar `companies-service` direto (rede
interna), o escopo ainda vale.

- O header `X-User-Scope` (lista de CNPJ) ou o claim `carteira` viaja até o serviço.
- Todo repository de consulta por empresa **recebe** o escopo e o aplica:
  `WHERE cnpj IN (:carteira)` — imposed no SQL, não pós-filtro em Python.
- Service com `escopo = ("*",)` (admin) passa tudo.
- **Nunca** devolver linha fora do escopo, nem em contagem de total.

## Autorização no backend, sempre

- Ocultar botão no Angular é **UX**, não segurança. A API valida role/scope em **todo** endpoint.
- Falha de autorização → `403` com `code: "PERMISSAO_NEGADA"`, sem revelar se o recurso existe (`404` para recurso
  fora do escopo, para não vazar existência).

## Checklist de segurança por endpoint

- [ ] Autenticado (JWT válido, não expirado)?
- [ ] Role tem a permissão do recurso?
- [ ] Escopo de CNPJ aplicado **no SQL**?
- [ ] Sem dado sensível no log e na resposta de erro?
- [ ] Sem IDOR (o `empresa_id` do path é validado contra o escopo)?
- [ ] Rate limit aplicado no gateway?

## Secrets

- Segredo **só** por variável de ambiente. `.env.example` versionado com placeholders.
- Chave de assinatura JWT por ambiente; em produção, secret manager — **nunca** no repositório.
- Hash de senha: **argon2id** (argon2-cffi). Nunca MD5/SHA1/SHA256 puro.
- `.gitignore` cobrindo `.env`, `*.pem`, `*.key`, `secrets/`.
- Rotação de chave: o verificador aceita `kid` (key id) e mantém a chave anterior válida por um período de transição.

## Front

- **Nunca** expor segredos no bundle. `environment.ts` só tem URLs públicas.
- Token: preferir `HttpOnly cookie` + refresh. Se usar `localStorage`, registrar o risco XSS em ADR
  (`docs/adr/`) e nunca gravar o **refresh token** lá.
- XSS: **nunca** `innerHTML` com dado do servidor sem sanitização explícita e revisada.
- `npm audit` no CI; bloquear dependência com vulnerabilidade alta.

## Auditoria

- Ações sensíveis (login, mudança de papel, grant de escopo, reprocessamento) geram **trilha de auditoria**:
  `audit.registro` com `actor_id`, `acao`, `recurso`, `ip`, `trace_id`, `timestamp`.
- Trilha **append-only** — nunca update nem delete.

## Checklist rápido de code review

- [ ] Todo endpoint novo valida role/scope?
- [ ] O escopo de CNPJ está no SQL, não em Python pós-filtro?
- [ ] Erros não vazam detalhe interno?
- [ ] Segredo fora do código?
- [ ] Entrada do usuário sanitizada e parametrizada no SQL?
- [ ] Audit trail para ação sensível?
