# Spec 05 — Credit Service

## Objetivo

Apurar o **crédito de ICMS sobre imobilizado** (CIAP) por empresa e
competência, gerando:

- **Saldo de CIAP** por competência (`SaldoCiap`).
- **Parcelas** 1..48 com a 48ª absorvendo o resíduo de centavos.
- **Estorno proporcional** na baixa (`BA`) e na perda por índice de
  participação zero.
- **Sinalização** quando o saldo remanescente ultrapassa o limite do
  **regime Presumido**.

## Contratos

```python
# shared/contracts/credito/ciap.py (estender)

class SaldoCiap(BaseModel):
    cnpj: str
    competencia: Competencia
    saldo_anterior: Money
    entradas: Money             # IM + IA
    estornos: Money
    perdas_participacao: Money
    saldo_final: Money
    total_parcelas: int = Field(ge=0)
    limite_apropriacao: Money | None
    excedeu_limite: bool

class ParcelaCiap(BaseModel):
    numero: int                 # 1..48
    valor: Money
    competencia: Competencia

class ApuracaoCiap(BaseModel):
    cnpj: str
    competencia: Competencia
    saldo: SaldoCiap
    parcelas: list[ParcelaCiap]
    indice_participacao_medio: Percentual | None
    tempo_apropriacao_meses: int  # 48 no Real; limitado no Presumido
    avisos: list[str]
```

## Regras do domínio (não-negociáveis)

- **Parcela n**:
  ```
  n = floor((meses_decorridos - 1) / 12) + 1
  ```
  com `meses_decorridos = (data_aquisicao_ate_competencia) em meses + 1`.
- **Valor da parcela**: `valor_base_credito / 48`, **quantizado a 2 casas**,
  `ROUND_HALF_UP`. A 48ª parcela absorve o resíduo para que a soma feche
  exatamente no valor base.
- **Estorno na baixa (`BA`)**:
  ```
  estorno = saldo_credito_do_bem * indice_participacao * (meses_restantes / 48)
  indice = 0   → estorno total
  indice < 1  → estorno proporcional
  ```
  Saldo da competência zero → estorno 0 (sem erro).
- **Perda por não-tributação** (`indice < 1`): o saldo do CIAP na
  competência é reduzido em `saldo_anterior * (1 - indice)`.
- **Limite do Presumido** (Lei 9.249/1995, art. 26, §3º, III): quando o saldo
  remanescente ultrapassa `LimiteApropriacao(uf, regime).valor`, marcar
  `excedeu_limite=True` e adicionar um aviso (nunca truncar o saldo).
- **Regime**: `RegimeTributario.limita_apropriacao` é `True` para `PRESUMIDO`.
- **Arredondamento**: tudo `Decimal`; agregar em `Decimal` desde a origem;
  arredondar só na fronteira (resposta HTTP).

## Fluxo de apuração por competência

```
SaldoAnterior  ──► (entradas) ──► (perdas) ──► (estornos) ──► SaldoFinal
       │                                │
       └─► GeraParcelas(48) ◄────────────┘
                │
                └─► ApuracaoCiap
```

1. Carregar `G110` (saldo anterior e coeficientes).
2. Carregar `G125` do período e separar em: `IM` (entrada), `IA` (incremento),
   `BA` (baixa).
3. Carregar `G130`/`G140` + `C100`/`C170` para obter valor e ICMS de cada
   bem adquirido (entrada nova).
4. Calcular índice de participação por bem: `vl_icms_bem / vl_total_bem`.
5. Acumular entradas, perdas, estornos. **Estornos sempre explícitos**
   (Lei 8.200/1991; art. 73 do RICMS/2000 — versão SP).
6. Gerar 48 parcelas com a regra da 48ª absorvendo o resíduo.
7. Comparar saldo final com `LimiteApropriacao`.

## Fronteira e camadas

```
interfaces/http/routers/credito.py
   │
application/use_cases/apurar_ciap.py
   ├─ domain/services/calculo_parcela.py
   ├─ domain/services/calculo_estorno.py
   └─ infrastructure/persistence/sqlite_apuracao_repository.py
```

## API exposta

- `POST /api/v1/credito/{cnpj}/apurar?competencia=AAAA-MM` (chamado pelo
  worker após matching).
- `GET /api/v1/credito/{cnpj}/saldo?competencia=AAAA-MM`.
- `GET /api/v1/credito/{cnpj}/parcelas?competencia=AAAA-MM`.
- `GET /api/v1/credito/{cnpj}/extrato?de_competencia=...&ate_competencia=...`.

## Performance

- 5 anos × 12 competências × 400 empresas = 24.000 apurações; cada uma
  gera 48 parcelas. Volume: ~1.15 M linhas de parcelas. SQLite aguenta com
  índice `(cnpj, competencia)`.

## Casos de borda (obrigatórios nos testes)

1. Soma de 48 parcelas = valor base exato (regra do resíduo na 48ª).
2. Baixa com índice 0 → estorno total do saldo do bem.
3. Baixa com índice 0.7 → estorno `saldo * 0.7 * (meses_restantes / 48)`.
4. Competência sem saldo → estorno 0, sem erro, evento registrado.
5. Saldo final > limite do Presumido → `excedeu_limite=True` + aviso.
6. Regime Real: `excedeu_limite=False` mesmo com saldo alto.
7. Bem integralizado (sem crédito) → 48 parcelas com valor 0; nenhuma
   falha.
8. `LimiteApropriacao` ausente para a UF → `ParametroTributarioNaoEncontrado`,
   **nunca** assumir 0.

## Critérios de aceite

- `test_deve_fechar_a_soma_das_48_parcelas_no_valor_base_exato` passa.
- `test_deve_estornar_proporcionalmente_ao_indice_de_participacao` passa.
- `test_deve_sinalizar_excedeu_limite_no_regime_Presumido` passa.
- `test_deve_rejeitar_parametro_ausente_sem_zero_silencioso` passa.
- Cobertura ≥ 80% em `domain/` e `application/`.
