# 10 — Observabilidade, DevOps e Operação

## Princípio

> **A massa de dados é grande e o processamento é longo. Se o usuário não consegue ver o que está acontecendo, o
> sistema parece quebrado.** Observabilidade não é opcional neste projeto — é parte da entrega.

## Logs

- `logging` estruturado, formato **JSON** em produção, texto colorido em desenvolvimento.
- Todo log de negócio em **português**, com `extra` de contexto.

```python
logger.info(
    "Arquivo SPED processado",
    extra={
        "cnpj": str(cnpj),
        "competencia": competencia.valor,
        "arquivo_id": arquivo.id,
        "registros": total_registros,
        "duracao_ms": duracao_ms,
        "trace_id": trace_id,
    },
)
```

- Níveis: `DEBUG` (técnico), `INFO` (evento de negócio), `WARNING` (divergência/retry), `ERROR` (falha com causa),
  `CRITICAL` (serviço fora do ar).
- **Nunca** logar o conteúdo integral de XML/SPED. Logar identificadores: chave, valor, competência.
- **Nunca** logar senha, token, `Authorization`, ou dado fiscal do cliente além do necessário.

### Correlation ID

- `trace_id` (W3C `traceparent` / `X-Trace-Id`) gerado no gateway e propagado a **todos** os serviços via header.
- Logs incluem `trace_id`. Um erro no worker aponta para a requisição que o originou.

## Métricas (Prometheus)

| Métrica | Tipo | Uso |
|---|---|---|
| `ciap_arquivos_processados_total` | counter | Throughput |
| `ciap_arquivo_duracao_segundos` | histogram | Latência por arquivo (por etapa) |
| `ciap_processamento_pendente` | gauge | Fila atual |
| `ciap_empresas_concluidas` | gauge | Progresso global (400 empresas) |
| `ciap_divergencias_detectadas_total` | counter | Resultado de negócio |
| `ciap_credito_total_reais` | gauge | Saldo de crédito apurado |
| `ciap_lock_conflitos_total` | counter | Lock por CNPJ em espera |
| `ciap_sse_conexoes_ativas` | gauge | Clientes SSE conectados |
| `ciap_erros_por_servico` | counter | Saúde |

- Labels **de baixa cardinalidade**: `servico`, `etapa`, `resultado`, `regime`. **Nunca** `cnpj` como label
  (400+ valores × 60 competências = explosão de cardinalidade). Para CNPJ, use **log** + **trace**.

## Health checks

- `GET /health/live` — processo vivo (sem I/O). Usado por Docker healthcheck.
- `GET /health/ready` — pronto (banco, Redis, storage acessíveis). Usado pelo Compose `depends_on: service_healthy`.
- O gateway **não** roteia para serviço não-healthy.

## Docker

- Uma imagem por serviço. **Multi-stage build**: estágio `builder` compila deps, estágio final só com o runtime.
- Usuário **não-root** no container.
- `PYTHONUNBUFFERED=1`, `PYTHONDONTWRITEBYTECODE=1`.
- `.dockerignore` com `__pycache__`, `.venv`, `tests`, `*.sqlite`, `.env`.
- **Healthcheck** em cada serviço no `docker-compose.yml`.
- Volumes nomeados por serviço — **nunca** bind-mount de `./data` compartilhado entre serviços.

```yaml
services:
  processing-worker:
    build: ./services/processing-worker
    environment:
      REDIS_URL: redis://redis:6379/0
      DATA_DIR: /data
    volumes:
      - worker-data:/data          # exclusivo deste serviço
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request;urllib.request.urlopen('http://localhost:8000/health/live')"]
      interval: 15s
      timeout: 5s
      retries: 3
```

## Makefile

| Target | Ação |
|---|---|
| `make up` / `make down` | Sobe/desce o stack |
| `make logs-<servico>` | Acompanha os logs |
| `make migrate-<servico>` | Aplica migrations do serviço |
| `make test` | Testes de todos os serviços |
| `make lint` / `make format` | Ruff + mypy + eslint |
| `make seed` | Popula empresas e parâmetros fiscais de teste |
| `make fixture-dataset` | Gera massa sintética de SPED/XML para carga |

## Runbooks (docs/runbooks/)

| Runbook | Conteúdo |
|---|---|
| `ingestao-lenta.md` | Diagnóstico de fila parada, worker morto, lock retido |
| `reprocessar-empresa.md` | Reprocessar CNPJ/competência com segurança (idempotência) |
| `worker-travado.md` | Recuperar job em dead-letter, XAUTOCLAIM, liberar lock |
| `sse-desconectado.md` | Diagnóstico de stream de progresso |
| `divergencia-divergente.md` | Investigar divergência de conciliação CIAP |
| `migracao-postgres.md` | Migração de SQLite para PostgreSQL (caminho planejado) |

## Alertas (MVP)

- Worker sem consumer ativo por > 5 min.
- `ciap_arquivo_duracao_segundos` p95 acima do limite.
- Lock por CNPJ retido > 30 min.
- Fila com backlog > limite configurado.
- Erro 5xx > 1% em 5 min.

## Versionamento e deploy

- Sem CI/CD no MVP: `make up --build` em ambiente de homologação.
- Deploy de serviço = subir **um** container. Microsserviço é exatamente para isso.
- Banco do serviço: migration roda no startup (idempotente) — aceitável no MVP.
- Rollback: `docker compose up -d --build <servico>` com a tag anterior. Banco exige migration reversível
  (por isso a regra expand/contract).

## Checklist de operação

- [ ] Healthcheck em todos os serviços?
- [ ] Logs em JSON com `trace_id`?
- [ ] Métricas com cardinalidade controlada?
- [ ] Alertas configurados?
- [ ] Runbook existe para o modo de falha mais provável?
- [ ] Volume exclusivo por serviço?
- [ ] Nada de segredo no repositório ou na imagem?
