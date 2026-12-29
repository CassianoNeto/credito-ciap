# Contratos Compartilhados (`shared/contracts`)

Fonte única de verdade da API entre os microsserviços do Credito-CIAP.

## Regras invioláveis

1. **Contrato é dado puro.** Apenas modelos Pydantic, DTOs de evento e enums. **Nenhuma lógica**, nenhuma regra de
   negócio, nenhum acesso a I/O, nenhum import de ORM ou framework web.
2. **Sem import de serviço.** Um microsserviço nunca importa o código de outro. Compartilhamento de dados acontece
   **só** por este pacote.
3. **Entrada separada de saída.** `*Create` / `*Update` / `*Query` (entrada) ≠ `*Response` / `*Summary` (saída).
4. **Dinheiro em `Decimal`.** Nunca `float`. Percentuais e índices também.
5. **Datas em `date` / `datetime` timezone-aware.** Nunca string.
6. **Versão explícita.** `schema_version` nos eventos de fila e no payload SSE. Mudança incompatível → novo pacote
   `v2`, mantendo `v1` em paralelo durante a transição.
7. **Ausência tem semântica declarada.** Campo opcional ausente = "não aplicável"; campo presente com `null` =
   "sem valor". Nunca use `Optional` para esconder erro.

## Versionamento

- Mudança **compatível** (adicionar campo opcional, ampliar enum) → permanece na versão atual.
- Mudança **incompatível** (remover campo, renomear, mudar tipo, estreitar enum) → `v2`.
- Enum: **sempre** cliente trata valor desconhecido com fallback seguro, para tolerar adição futura de valor.

## Estrutura

```
contracts/
├── common/       # paginacao, envelope de erro, tipos base
├── empresas/     # companies-service
├── sped/         # sped-service
├── xml/          # xml-service
├── credito/      # credit-service
├── analitica/    # analytics-service (inclui contrato SSE)
├── ingestao/     # ingestion-service
└── eventos/      # eventos de fila / pub-sub
```

## Uso nos serviços

```toml
# services/<servico>/pyproject.toml
dependencies = [
    "ciap-contracts",
]

[tool.uv.sources]
ciap-contracts = { path = "../../shared/contracts", editable = true }
```

```dockerfile
# Dockerfile
COPY shared/contracts /app/shared/contracts
RUN pip install --no-cache-dir /app/shared/contracts
```
