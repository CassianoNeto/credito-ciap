# credit-service

Apuracao do **credito de ICMS sobre imobilizado (CIAP 1/48)** por empresa e
competencia.

## O que faz

Recebe os registros do Bloco G do SPED Fiscal (0300, G110, G125) do
`sped-service`, apura o credito de cada bem em 48 parcelas, e grava o saldo
por competencia no proprio banco (um arquivo SQLite por CNPJ).

Regas aplicadas:

- **Rateio 1/48**: o credito do bem e dividido em 48 parcelas iguais. A 48a
  absorve o residuo de centavos, para que a soma feche exatamente no valor
  base - nunca ha erro acumulado.
- **Indice de participacao**: `vl_icms_bem / vl_total_bem`. O credito gerado
  pelo bem e `vl_icms x indice`.
- **Perda por nao tributacao**: `credito_base x (1 - indice)` reduz o saldo
  da competencia.
- **Estorno na baixa** (`BA`, `AT`, `PE`, `OT`): proporcional ao indice de
  participacao e a fracao de meses restantes. Indice zero (bem
  integralizado) e saida por perecimento (`PE`) estornam o saldo
  remanescente **total**.
- **Limite do Presumido**: quando o saldo remanescente ultrapassa o limite
  do regime, o sistema **sinaliza** (aviso + `excedeu_limite`) e **nunca
  trunca** o saldo.
- **Conciliacao**: as entradas apuradas sao comparadas com o ICMS declarado
  no `G110`. Divergencia maior que R$ 0,01 vira aviso, nunca erro fatal.

## Como rodar

```powershell
make up                      # stack completo (compose)
cd services/credit-service
pip install -e ".[dev]"
uvicorn main:app --reload
```

## Variaveis de ambiente

| Variavel | Padrao | Descricao |
|---|---|---|
| `SERVICO` | `credit-service` | Nome do servico (log) |
| `AMBIENTE` | `desenvolvimento` | Ambiente (log) |
| `HOST` / `PORTA` | `0.0.0.0` / `8000` | Bind do HTTP |
| `DIRETORIO_DADOS_CREDITO` | `./data/credito` | Diretorio dos arquivos SQLite, um por CNPJ |
| `CACHE_ENGINES_MAXIMO` | `32` | Engines SQLite abertos simultaneamente |
| `CAMINHO_CATALOGO_PARAMETROS` | `./data/credito/parametros-tributarios.sqlite` | Banco do catalogo de parametros |
| `URL_SPED_SERVICE` | `http://sped-service:8000` | Endpoint base do sped-service |
| `TIMEOUT_HTTP_SPED` | `30.0` | Timeout das chamadas ao sped-service (s) |
| `LOG_NIVEL` | `INFO` | Nivel de log |
| `LOG_FORMATO_JSON` | `false` | Log em JSON |

## Endpoints

| Metodo | Path | Descricao |
|---|---|---|
| `POST` | `/api/v1/credito/{cnpj}/apurar?competencia=AAAA-MM&uf=SP&regime=REAL` | Apura a competencia e persiste o saldo |
| `GET` | `/api/v1/credito/{cnpj}/saldo?competencia=AAAA-MM` | Saldo apurado na competencia |
| `GET` | `/api/v1/credito/{cnpj}/parcelas?competencia=AAAA-MM` | Parcelas apropriadas na competencia |
| `GET` | `/api/v1/credito/{cnpj}/extrato?de_competencia=...&ate_competencia=...` | Extrato de parcelas do periodo |
| `GET` | `/health/live` / `/health/ready` | Saude do processo |

Rota interna: o `processing-worker` invoca `/apurar` via HTTP depois do
cruzamento SPED x XML. Nao expor direto ao usuario final sem o gateway.

## Parametros tributarios (limite do Presumido)

O limite de apropriacao do regime Presumido e um **parametro versionado**
(vigencia + fundamento legal), guardado no catalogo
`parametros-tributarios.sqlite` - nunca e constante no codigo.

**O catalogo nasce vazio.** Enquanto o limite vigente de cada UF nao for
cadastrado, a apuracao de empresa do regime Presumido devolve
`422 PARAMETRO_TRIBUTARIO_NAO_ENCONTRADO` - erro explicito, jamais um
limite zero silencioso. No regime Real nao ha limite e a apuracao funciona
normalmente.

Para cadastrar um limite (com o valor legal validado por UF):

```python
await repositorio_parametros.registrar(
    LimiteApropriacao(
        uf="SP",
        regime=RegimeTributario.PRESUMIDO,
        valor=Decimal("48000.00"),
        vigencia_inicio=date(2026, 1, 1),
        vigencia_fim=None,
        meses_apropriacao=48,
        fundamento_legal="art. 26, §3º, III, Lei 9.249/1995",
    )
)
```

## Testes

```powershell
cd services/credit-service
python -m pytest --cov=domain --cov=application
```

Cobertura atual: **97%** em `domain/` e `application/` (minimo do projeto:
80%). Os casos de borda da spec 05 estão em
`tests/unit/domain/` e `tests/unit/application/`.

## Estrutura

```
domain/         regras puras do CIAP 1/48 (sem I/O, sem framework)
  value_objects/  competencia, indice, limite, parcela, tipo de movimentacao
  entities/       bem, movimentacao, saldo
  services/       calcular rateio, parcelas, estorno, perda; verificar limite
application/    casos de uso + ports (interfaces de saida)
  ports/          fonte do Bloco G, parametros, persistencia da apuracao
  services/       apuracao dos bens
  use_cases/      ApurarCiapUseCase
infrastructure/ adapters (HTTP para o sped-service) + persistencia SQLite
interfaces/     HTTP: routers, schemas, dependencies
core/           config, container de DI, handlers de erro
```
