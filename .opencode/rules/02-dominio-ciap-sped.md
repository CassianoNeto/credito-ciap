# Regras de Domínio Fiscal (CIAP / SPED Fiscal / XML)

> **Aviso**: material de engenharia, **não** parecer fiscal. Regras tributárias mudam por UF e por legislação. Todo
> parâmetro deve ser versionado com vigência e validado contra a legislação vigente na competência.

## 1. Escopo Temporal

60 competências (5 anos) por empresa, suportando reprocessamento idempotente por CNPJ + Competencia.

- `Competencia` = value object com `ano` e `mes`, sempre o primeiro dia do mês.
- SPED Fiscal é **mensal**, com competência do mês período do arquivo.
- Chave de idempotência do processamento: `(cnpj, competencia, tipo_arquivo, sha256)`.
- Reprocessamento usa **upsert** por chave natural — nunca duplica registro.
- Intervalos de consulta: `de_competencia` / `ate_competencia` como `Competencia`.

## 2. Registros Obrigatórios do SPED Fiscal (EFD ICMS/IPI)

| Registro | Significado | Campos-chave |
|---|---|---|
| `0000` | Identificação da empresa e período | `COD_EST`, `CNPJ`, `IE`, `DT_INI`, `DT_FIM`, `COD_FIN` |
| `0300` | Cadastro de bens ou componentes do ativo imobilizado | `COD_ITEM`, `DESCR_ITEM`, `TIP_ITEM`, `CLASS_ITEM`, `NCM`, `VL_ITEM` |
| `0305` | Componentes do imobilizado | `COD_ITEM`, `COD_ITEM_COMP`, `QT_COMP` |
| `G110` | ICMS – Ativo Permanente – CIAP | `VL_BC_TOT`, `VL_ICMS`, `COD_PIS`, `COD_COFINS`, coeficientes de creditamento |
| `G125` | Movimentação de bem ou componente | `COD_ITEM`, `MOVIMENTO` (`SI` saldo inicial, `IM` imobilização, `IA` ?, `CI` ?, `MC` ?, `BA` baixa, `AT`?, `PE`?), `VL_ITEM`, `DT_MOV`, `COD_PIS`, `COD_COFINS` |
| `G130` | Identificação do documento fiscal e do item relacionado ao bem | `CHV_NFE`, `COD_ITEM`, `VL_ITEM` |
| `G140` | Item do documento fiscal (detalhe do bem) | `CHV_NFE`, `COD_ITEM`, `NUM_ITEM`, `COD_PROD`, `VL_ITEM` |
| `C100` | Nota fiscal de entrada (documento) | `COD_PART`, `COD_MOD`, `COD_SIT`, `CHV_NFE`, `VL_TOT`, `VL_ICMS` |
| `C170` | Itens da nota fiscal de entrada | `NUM_ITEM`, `COD_PROD`, `NCM`, `CFOP`, `UNID`, `QTD`, `VL_ITEM`, `VL_ICMS` |

### O que cada registro alimenta no produto

```
0000        -> identifica empresa + competência do arquivo (validação de escopo)
0300 / 0305 -> catálogo de bens: código, descrição, NCM, classificação contábil
G110        -> saldo CIAP do período + índices de participação (crédito)
G125        -> MOVIMENTAÇÕES do imobilizado no período (entrada, baixa, transferência)
G130 / G140 -> vínculo bem <-> documento fiscal (CHV_NFE) = SPED x XML
C100 / C170 -> notas de entrada com CFOP e NCM do item
```

### Movimentações `G125` — semântica

| Código | Significado | Efeito no cálculo |
|---|---|---|
| `SI` | Saldo inicial | Base do saldo de abertura |
| `IM` | Imobilização (aquis. de bem) | **Entrada** no CIAP → gera crédito 1/48 |
| `IA` | Incremento de valor / ajuste | Ajuste de base do crédito |
| `CI` | Correção de informação | Ajuste de dado |
| `MC` | Mudança de categoria/classificação | Reclassificação (altera rateio) |
| `BA` | Baixa | **Saída** → estorno proporcional do crédito |
| `AT` | Ativação | Entrada por ativação |
| `PE` | Transferência/penoridade | Pode alterar a UF de tributação |

> Trate a tabela acima como **hipótese de implementação a confirmar com o layout oficial vigente**. Os códigos
> `IA`, `CI`, `MC`, `AT`, `PE` devem ser validados contra o manual EFD ICMS/IPI da competência antes de entrar em
> produção — e o parser deve **recusar** código desconhecido em vez de ignorá-lo em silêncio.

### Regra do Bloco G (coração do CIAP)

`G110` carrega o **saldo do CIAP** do período e os **coeficientes de creditamento** (índice de participação). `G125`
movimenta os bens. `G130`/`G140` ligam o bem ao documento fiscal. O CIAP é a **fotografia** do saldo de crédito.

- Coeficiente de participação (índice) = `VL_ICMS` / `VL_TOT` do bem no período. Se `< 1`, parte do crédito é
  **perda** e o saldo do CIAP reduz proporcionalmente.
- O saldo apurado no `G110` de uma competência **deve** bater com o saldo anterior **+ entradas − baixas** apuradas
  pelo próprio sistema. Divergência > `0.01` → **alerta de conciliação** (não erro fatal: SPED do cliente pode
  estar errado, e é justamente isso que o sistema deve reportar).

## 3. Cruzamento SPED x XML

### Chave primária de cruzamento

`CHV_NFE` (44 dígitos) + `NUM_ITEM` / `cProd` / `NCM`.

- `CHV_NFE` = 44 dígitos: 2 (cUF) + 14 (CNPJ emissor) + 2 (mod) + 3 (serie) + 9 (nNF) + 1 (tpEmis) + 1 (cDV) +
  8 (modFrete) + 4 (nItem) + 4 (cDV item) + 20 (cNF). Validar formato **e** DV (módulo 11) no value object.
- Chave de match: `(chave_nfe, num_item)`. Fallback: `(chave_nfe, cod_prod)`.
- `NCM` (8 dígitos) é o **elo semântico** — permite matching mesmo sem chave, e é o que classifica bem de uso.

### Heurística de identificação de possível imobilizado omitido no SPED

XMLs de entrada com CFOP de ativo imobilizado ou NCM de máquinas/equipamentos/veículos/TI acima de limite
configurável (ex.: R$ 1.200,00 — art. 15 da Lei 12.973/2014) ausentes no Bloco G (`G125`/`G130`).

### Critérios da heurística (todos configuráveis, versionados)

| # | Critério | Regra |
|---|---|---|
| 1 | CFOP de entrada de bem de uso | `1551`, `2551`, `3551` (aquisição), `1406`, `2406` (devolução), `1556`, `2556` |
| 2 | NCM de bem de uso | Capítulos 84–90 (máquinas, equipamentos, veículos, TI, instrumentos) — **lista configurável por UF** |
| 3 | Limite de capitalização | Valor do item ≥ `limite_capitalizacao` (padrão R$ 1.200,00 — art. 15, Lei 12.973/2014) |
| 4 | Ausência no Bloco G | Nenhum `G125` (movimentação) e nenhum `G130`/`G140` para a `CHV_NFE` na competência |
| 5 | Natureza da operação | Não é remessa/transferência/industrialização (CFOP de remessa não gera crédito ao adquirente) |
| 6 | Não é consumo | `INDESC`/`CEST`/`NCM` de compra para revenda → mercadoria, não imobilizado |
| 7 | Vigência | Competência do documento = competência do SPED (ou imediatamente anterior) |

> **Sobre o art. 15 da Lei 12.973/2014**: o R$ 1.200,00 é o piso de dedutibilidade do custo/valor do bem para
> streamlined, e o marco relevante para fins de **não-integralização ao estoque**. Não é a regra do CIAP (que trata
> de apropriação de crédito). Use-o como **filtro de materialidade**, e **jamais** como constante hardcoded: o valor
> é `ParametroCapitalizacao` versionado (vigência, UF, regime).

### Saída do cruzamento

```python
@dataclass(frozen=True, slots=True)
class DivergenciaImobilizado:
    chave_nfe: ChaveNFe
    num_item: int
    cod_prod: str
    ncm: str
    cfop: str
    valor_item: Decimal
    competencia: Competencia
    tipo: TipoDivergencia          # OMISSO_NO_SPED | VALOR_DIVERGENTE | BAIXA_NAO_REFLECTIDA
    confianca: Decimal             # 0..1
    criterios_atendidos: tuple[str, ...]
    impacto_fiscal_estimado: Decimal | None
```

- **Confiança** = pesos dos critérios atendidos. Regra determinística e explicável — nunca "score de ML" opaco.
- **Severidade**: `ALERTA` (divergência material) vs `INFORMATIVO` (diferença dentro da tolerância de R$ 0,01).
- Cada divergência guarda **evidência** (o XML e o registro SPED relacionados) para o contador auditar.

## 4. Cálculo de Crédito (1/48)

Controlar rigorosamente o número da parcela (`1` a `48`), estorno proporcional por saídas isentas/não tributadas
(índice de participação `G110`) e baixa antes do término dos 48 meses.

### Regras

- **Parcela**: `n` ∈ `[1, 48]`. `n = ⌊(meses_decorridos − 1) / 12⌋ + 1`, com base na **data de aquisição** do bem e
  na **competência** em que o crédito é apropriado.
- **Valor da parcela**: `valor_base_credito / 48`, calculado com `Decimal` e **quantizado a 2 casas**,
  `ROUND_HALF_UP`. A soma das 48 parcelas **deve** reverter exatamente ao valor base → **ajuste da última parcela**
  absorve o resíduo de centavos. Registre o ajuste explicitamente.
- **Estorno proporcional por baixa/saída**: na baixa (movimentação `BA`), estorna o **saldo remanescente** do bem
  proporcionalmente ao **índice de participação** (`G110`): `estorno = saldo_credito × índice_participação`.
  Se o bem foi totalmente isento/não tributado (`índice = 0`), o estorno é **total**.
- **Baixa antes do término dos 48 meses**: ao baixar, o CIAP daquela competência sai pela razão
  `meses_restantes / 48` do valor total; o restante é **estorno**, nunca "crédito perdido em silêncio".
- **Perda por não tributação**: `índice < 1` reduz o saldo do CIAP na competência, proporcionalmente.
- **Competência zero**: competência em que não há saldo → nada a estornar, mas o evento é registrado.

### Fórmulas canônicas

```
indice_participacao        = vl_icms_bem / vl_total_bem              (G110)
credito_bruto_por_competencia = vl_icms_bem × (indice_participacao)
parcela_n                  = floor((meses_decorridos - 1) / 12) + 1
valor_parcela              = round_half_up(credito_bruto / 48, 2)
saldo_credito              = saldo_anterior + entradas - estornos - perdas
estorno_na_baixa            = saldo_credito_do_bem × indice_participacao × (meses_restantes / 48)
```

> **Regime Presumido**: a apropriação do crédito de ICMS sobre imobilizado é **limitada** pela legislação
> (art. 26, §3º, III, Lei 9.249/1995, com redação da Lei 11.941/2009). Modele como `LimiteApropriacao` versionado
> por UF/regime/vigência e **sinalize** quando o saldo remanescente ultrapassar o limite. Nunca trate o Presumido
> como se fosse o Real.

### Arredondamento

- Todo valor monetário: `Decimal`, escala 2, `ROUND_HALF_UP` (IN RFB 1.161/2004).
- Percentuais/índices: `Decimal` com 6 casas.
- **Nunca** acumule erro de arredondamento: agregue em `Decimal` desde a origem; arredonde só na fronteira.
- Tolerância de conciliação: `Decimal("0.01")`. Acima disso, é divergência a reportar, não a absorver.

## 5. Modelagem de domínio

| Conceito | Modelagem |
|---|---|
| `ChaveNFe` | Value object — 44 dígitos + validação de DV módulo 11 |
| `CNPJ` | Value object — 14 dígitos + validação de DV |
| `Competencia` | Value object — `ano`/`mes` |
| `NCM` | Value object — 8 dígitos, com hierarquia (capítulo/posição) |
| `CFOP` | Value object — 4 dígitos, com categoria (entrada/saída) |
| `BienImobilizado` / `BemImobilizado` | Entidade — código, descrição, NCM, valor, data aquisição, rateio, tributos |
| `MovimentacaoBem` | Entidade — tipo (`SI`/`IM`/`BA`/...), valor, data, documento |
| `SaldoCiap` | Entidade — saldo anterior, entradas, estornos, perdas, saldo final, competência |
| `ParcelaCiap` | Value object — número (1..48), valor, competência |
| `IndiceParticipacao` | Value object — `Decimal` 0..1 |
| `DivergenciaImobilizado` | Entidade — tipo, confiança, critérios, evidência, impacto |
| `ParametroCreditario` | Value object — UF, NCM, regime, percentual, vigência, fundamento legal |
| `LimiteApropriacao` | Value object — UF, regime, limite, vigência, fundamento |
| `LimiteCapitalizacao` | Value object — valor, vigência, fundamento (art. 15, Lei 12.973/2014) |

### Regras de modelagem

- Parâmetros tributários **nunca** são constantes no código. São entidades versionadas com vigência.
- Consulta por **data**: `percentual = f(uf, ncm, regime, data_aquisicao, data_pagamento)`.
- Parâmetro ausente → **erro explícito** (`ParametroTributarioNaoEncontrado`), nunca `0` silencioso.
- Todo parâmetro guarda `fundamento_legal` — sem ele, o parâmetro não entra em produção.
- Regime tributário tem **vigência** (pode ser optante no ano-calendário), não é campo estático.

## Checklist de domínio para uma nova regra

- [ ] A regra depende de data/UF/regime? → versionada, não `if` no código.
- [ ] Tem `fundamento_legal` registrado?
- [ ] O que acontece quando o parâmetro não é encontrado? → erro explícito.
- [ ] É testável sem banco/rede? → deve estar no `domain/`.
- [ ] O arredondamento está definido **e** testado?
- [ ] Trata o caso limítrofe (primeira compra, venda no mesmo mês, bem integralizado)?
- [ ] O Parser rejeita registro/código desconhecido em vez de ignorá-lo?
