# Spec 04 — Matching Service

## Objetivo

Cruzar **NF-e/CT-e/NFS-e de entrada** (do `xml-service`) contra o **Bloco G
do SPED** (do `sped-service`) e gerar a lista de **candidatos a bem de uso
não escriturado no CIAP** — o objetivo primário do projeto.

## Contratos

```python
# shared/contracts/credito/ciap.py (estender)

class DivergenciaImobilizado(BaseModel):
    id: str
    cnpj: str
    chave_nfe: ChaveNfe
    numero_item: int
    codigo_produto: str
    ncm: str
    cfop: str
    descricao: str | None
    valor_item: Money
    competencia: Competencia
    tipo: TipoDivergencia         # OMISSO_NO_SPED | VALOR_DIVERGENTE | BAIXA_NAO_REFLECTIDA
    severidade: Severidade        # ALERTA | INFORMATIVO
    confianca: Percentual         # 0..1, regra deterministica
    impacto_fiscal_estimado: Money | None
    criterios_atendidos: list[str]
    detectado_em: datetime
```

## Fronteira e camadas

```
interfaces/http/routers/cruzamento.py
   │
application/use_cases/detectar_divergencias.py
   ├─ application/services/heuristica_bem_uso.py   ← regra deterministica, sem ML
   │     avaliar_criterios(item_xml, ncm_lista, ...) -> HeuristicaResultado
   └─ infrastructure/persistence/sqlite_divergencia_repository.py
```

## Heurística de bem de uso — **7 critérios versionados**

Todos os critérios são **configuráveis e versionados** (parâmetros com
vigência em `ParametrosTributarios`). Nenhum valor hardcoded.

| # | Critério | Regra |
|---|---|---|
| 1 | CFOP de entrada de bem de uso | ∈ {`1551`, `2551`, `3551`, `1406`, `2406`, `1556`, `2556`} |
| 2 | NCM de bem de uso | Lista por UF (capítulos 84–90); `ParametroNcmBemUso(uf, ncm)` |
| 3 | Valor ≥ limite de capitalização | `valor_item ≥ LimiteCapitalizacao(uf, data, regime).valor` (padrão R$ 1.200,00 — Lei 12.973/2014, art. 15) |
| 4 | Ausência no Bloco G | Nenhum `G125` (movimentação) nem `G130`/`G140` para a `chave_nfe` na competência |
| 5 | Não é remessa/transferência | CFOP ∉ {`1151`, `2151`, `3151`, `1351`, `2351`, `3351`} (CFOPs de transferência) |
| 6 | Não é consumo | `NCM` ∉ lista de "compra para revenda"; ausência de `CEST` que identificaria consumo |
| 7 | Vigência | `competencia_documento == competencia_sped` ou imediatamente anterior |

### Confiança (regra deterministica)

```
confianca = (criterios_atendidos / 7) * peso_ncm
peso_ncm   = 1.0 se NCM ∈ lista (cap. 84–90)
           = 0.5 se NCM ∈ lista estendida (cap. 68–71, 73, 76)
           = 0.0 caso contrario
severidade = ALERTA      se confianca >= 0.7 e valor >= limite_capitalizacao
           = INFORMATIVO caso contrario
```

> A regra deve ser **explicável** (não opaca) — o contador audita cada
> candidato com base nos critérios.

## Parâmetros versionados

```python
class ParametroTributario(BaseModel):
    vigencia_de: date
    vigencia_ate: date | None
    uf: Uf
    regime: RegimeTributario | None
    fundamento_legal: str
    # ...
class LimiteCapitalizacao(ParametroTributario): valor: Money
class ListaNcmBemUso(ParametroTributario): ncms: list[Ncm]
class CfopBemUso(ParametroTributario): cfops: list[Cfop]
```

Ausência de parâmetro vigente → `ParametroTributarioNaoEncontrado` (nunca `0`).

## Fluxo

1. Carregar itens de XML de entrada no período (`xml-service`).
2. Para cada item, aplicar critérios 1–3 (filtro barato, descarta rápido).
3. Para os sobreviventes, consultar `sped-service` (HTTP) por bens
   vinculados à `chave_nfe` (critério 4).
4. Calcular confiança e severidade.
5. Persistir em SQLite por CNPJ (`matching-{cnpj}.sqlite`).
6. Publicar via `matching.cruzamento.divergencia_criada` no Pub/Sub (consumido
   pelo `analytics-service`).

## API exposta

- `POST /api/v1/cruzamento/{cnpj}/executar?competencia=AAAA-MM` (chamado pelo
  worker após XML e SPED processados).
- `GET /api/v1/cruzamento/divergencias?cnpj=...&competencia=...&severidade=...`
  (consumido pelo dashboard).
- `GET /api/v1/cruzamento/{divergencia_id}` (drill-down com todos os
  critérios, valor monetário estimado e links para a NF-e original).

## Performance

- Cruzamento de **1.000 NF-e × 5 itens** = 5.000 itens: < 5 s por competência.
- Índice `(cnpj, chave)` no SQLite do `xml-service` e do `sped-service` para
  lookups por chave.

## Casos de borda (obrigatórios nos testes)

1. Item de NF-e que **está** vinculado a `G130` → não gera divergência.
2. Item com NCM fora de qualquer lista → descartado (severidade vazia).
3. Limite de capitalização muda em 01/01/2027 → cada item usa o vigente na
   data de emissão.
4. Regime **Presumido**: lista de NCMs aplicável é a mesma do Real (a
   diferença é o estorno/limite, não a detecção).
5. Item com valor exatamente no limite (R$ 1.200,00) → atende o critério 3
   (limite inclusivo).
6. Divergência persistida é reprocessada: `idempotency_key = sha256(chave+num_item+competencia)`.
7. XML cancelado → ignorado (não gera divergência).

## Critérios de aceite

- `test_deve_detectar_item_de_NF_e_sem_escrituracao_no_Bloco_G` passa.
- `test_deve_descartar_item_com_CFOP_de_remessa` passa.
- `test_deve_respeitar_o_limite_de_capitalizacao_vigente` passa.
- `test_deve_atribuir_severidade_ALERTA_apenas_quando_todos_os_criterios_pesados_batem` passa.
- Cobertura ≥ 80% em `domain/` e `application/`.
