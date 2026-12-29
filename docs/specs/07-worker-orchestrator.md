# Spec 07 — Orquestrador do Processing Worker

## Objetivo

Trocar o `ExecutorEtapaVazio` atual do `processing-worker` por um **orquestrador
HTTP** que chama, em ordem, os serviços `sped`, `xml`, `matching` e `credit`
para cada empresa/competência.

## Fronteira e camadas

```
application/ports/executor_etapa.py          (Protocol ExecutorEtapa)
application/use_cases/processar_empresa.py  (sem mudança)

infrastructure/adapters/
   executor_orquestrador.py                  (implementa ExecutorEtapa)
   http_client_empresa.py                    (httpx.AsyncClient dedicado)
```

## Sequência de chamadas (por etapa)

```
LENDO_SPED       → POST sped-service /api/v1/sped/{cnpj}/processar?competencia=...
PARSEANDO_SPED   → idempotente (já é o processamento do sped)
LENDO_XML        → POST xml-service  /api/v1/xml/{cnpj}/processar?competencia=...
CRUZANDO_XML     → POST matching-service /api/v1/cruzamento/{cnpj}/executar?competencia=...
CALCULANDO_CIAP  → POST credit-service /api/v1/credito/{cnpj}/apurar?competencia=...
```

Cada chamada retorna `202` com `id_execucao`; o worker persiste o status
**antes** de chamar o próximo serviço (regra do "liberado para o dashboard
na hora").

## Contrato da port (inalterado)

```python
class ExecutorEtapa(Protocol):
    async def executar(self, etapa: EtapaProcessamento, job: JobProcessamento) -> ResultadoEtapa: ...
```

`ResultadoEtapa` ganha dois campos opcionais:

```python
@dataclass(frozen=True, slots=True)
class ResultadoEtapa:
    itens_total: int = 0
    itens_processados: int = 0
    divergencias: int = 0          # populado pelo matching
    mensagem: str | None = None
    id_execucao: str | None = None # novo — correlaciona com os outros serviços
```

## Resiliência

- **Timeout**: 5 minutos por chamada (configurável). Estouro →
  `DestinoTimeout` → status `ERRO` da empresa + retentativa com backoff.
- **Idempotência**: cada serviço remoto expõe `idempotency_key`; o worker
  a repassa com o mesmo `JobProcessamento.idempotency_key`.
- **Trace id**: o `X-Trace-Id` do job é propagado a todas as chamadas
  HTTP.
- **Lock por CNPJ**: inalterado — o worker já garante **um** escritor por
  CNPJ; ele é o único a chamar os outros serviços para aquela empresa na
  competência.
- **Falha isolada**: erro do `matching-service` não derruba o
  `credit-service` subsequente — cada chamada é independente.

## Concorrência

- `WORKER_CONCORRENCIA` continua a limitar o número de empresas
  processadas em paralelo. Cada empresa faz suas 4 chamadas HTTP
  sequencialmente (não paraleliza entre etapas para preservar a ordem
  da máquina de estados).
- `httpx.AsyncClient` dedicado para o orquestrador (mesmo pool do
  gateway); limites: `max_connections=64`, `max_keepalive_connections=16`.

## Configuração

```python
# processing-worker/core/config.py (estender)

sped_service_url: str
xml_service_url: str
matching_service_url: str
credit_service_url: str
orchestrator_timeout_segundos: int = 300
orchestrator_max_retries: int = 2
```

## Testes

- **Unidade (com fakes)**: `ExecutorOrquestrador` testado com um
  `httpx.MockTransport` que responde a cada rota — valida a sequência,
  o `idempotency_key` e o `X-Trace-Id`.
- **Integração**: não requer (os serviços remotos são stubs no MVP);
  quando existirem, um `docker compose run processing-worker` com um job
  de teste dispara o fluxo.

## Casos de borda (obrigatórios nos testes)

1. `matching-service` retorna `5xx` → `DestinoIndisponivel` → status `ERRO`.
2. `sped-service` retorna `404` (arquivo não ingerido) → `IdempotenciaFalha`
   → status `ERRO` com mensagem clara.
3. Duas chamadas para o mesmo `competencia` (reprocessamento) → o segundo
   serviço retorna "já processado" → não duplica o efeito.
4. `idempotency_key` igual entre job 1 e job 2 → ambos terminam com o
   mesmo resultado.
5. Lock por CNPJ já detido por outro worker → `LockNaoAdquirido` →
   não chama nenhum serviço (consistente com a spec atual).

## Critérios de aceite

- `test_deve_chamar_sped_em_seguida_de_xml_em_seguida_de_matching_em_seguida_de_credit` passa.
- `test_deve_propagar_trace_id_para_todos_os_servicos` passa.
- `test_deve_marcar_status_ERRO_quando_matching_retorna_5xx` passa.
- `test_deve_nao_chamar_nenhum_servico_quando_o_lock_ja_esta_adquirido` passa.
- A máquina de estados continua emitindo progresso a cada transição (o
  dashboard navega durante o processamento).
