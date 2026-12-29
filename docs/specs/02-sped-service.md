# Spec 02 — SPED Service

## Objetivo

Parsear o **SPED Fiscal EFD ICMS/IPI** persistido pelo ingestion-service,
gravando em SQLite por CNPJ os registros necessários para:

1. Catálogo de bens (`0300`, `0305`).
2. Saldo CIAP do período e coeficientes (`G110`).
3. Movimentações do imobilizado (`G125`).
4. Vínculo bem ↔ documento fiscal (`G130`, `G140`).
5. Notas de entrada com item e NCM (`C100`, `C170`).
6. Identificação do arquivo e período (`0000`).

## Contratos

```python
# shared/contracts/sped/registros.py (já existe, manter)

class Registro0000(BaseModel): ...   # CNPJ, IE, DT_INI, DT_FIM, COD_FIN, UF
class Registro0300(BaseModel): ...   # CAD_ITEM: COD_ITEM, DESCR_ITEM, TIP_ITEM, NCM
class Registro0305(BaseModel): ...   # COD_ITEM_COMP, QT_COMP
class RegistroG110(BaseModel): ...   # VL_BC_TOT, VL_ICMS, COD_PIS, COD_COFINS
class RegistroG125(BaseModel): ...   # MOVIMENTO (SI/IM/IA/CI/MC/BA/AT/PE), DT_MOV, VL_ITEM
class RegistroG130(BaseModel): ...   # CHV_NFE, COD_ITEM
class RegistroG140(BaseModel): ...   # CHV_NFE, NUM_ITEM, COD_PROD, VL_ITEM
class RegistroC100(BaseModel): ...   # CHV_NFE, COD_MOD, COD_SIT, VL_TOT, VL_ICMS
class RegistroC170(BaseModel): ...   # NUM_ITEM, COD_PROD, NCM, CFOP, QTD, VL_ITEM, VL_ICMS
```

## Fronteira e camadas

```
interfaces/http/routers/sped.py            (POST /api/v1/sped/arquivos/{id}/processar)
   │
application/use_cases/parsear_sped.py      (orquestra: abrir do MinIO, parsear, persistir)
   ├─ application/services/parser_sped.py  (generator[Registro] linha-a-linha, **sem** carregar o arquivo inteiro)
   └─ infrastructure/persistence/sqlite_*.py (um arquivo por CNPJ: sped-{cnpj}.sqlite)
```

## Regras do parser (não-negociáveis)

- **Streaming**: `for line in arquivo: yield Registro.parse(line)`. Arquivo de
  5 anos ≅ centenas de MB — jamais `read()` inteiro.
- **Registro desconhecido**: levantar `SpedRegistroDesconhecido(tipo)` — nunca
  ignorar em silêncio. O efeito colateral: o teste `test_deve_recusar_registro_desconhecido`
  entra no `parser_sped.py`.
- **Pipes inválidos** (quantidade diferente da esperada para o tipo):
  `SpedFormatoInvalido`. Erro estrutural, não registro desconhecido.
- **Validação de DV**: a chave em `G130`/`G140` deve passar no módulo 11
  (`ChaveNfe` em `contracts/common/tipos.py`); caso contrário, registrar
  `CHAVE_INVALIDA` e continuar (não abortar o arquivo inteiro).
- **Reescrita de tipo `IA/CI/MC/AT/PE`**: o parser não decide o efeito
  contábil — apenas persistem o código literal. A tradução é do `credit-service`.
- **PRAGMAs do SQLite**: aplicadas na abertura da conexão (WAL, FK,
  `busy_timeout`, `cache_size`).

## Layout da tabela

```sql
CREATE TABLE IF NOT EXISTS registro_0000 (cnpj TEXT, dt_ini TEXT, dt_fim TEXT, cod_fin TEXT, uf TEXT, PRIMARY KEY(cnpj));
CREATE TABLE IF NOT EXISTS bem_cadastro (cnpj TEXT, cod_item TEXT, descr TEXT, tip_item TEXT, ncm TEXT, class_item TEXT, vl_item REAL, PRIMARY KEY(cnpj, cod_item));
CREATE TABLE IF NOT EXISTS bem_componente (cnpj TEXT, cod_item TEXT, cod_item_comp TEXT, qt_comp REAL, PRIMARY KEY(cnpj, cod_item, cod_item_comp));
CREATE TABLE IF NOT EXISTS ciap_saldo (cnpj TEXT, competencia TEXT, vl_bc_tot TEXT, vl_icms TEXT, cod_pis TEXT, cod_cofins TEXT, PRIMARY KEY(cnpj, competencia));
CREATE TABLE IF NOT EXISTS bem_movimento (cnpj TEXT, cod_item TEXT, movimento TEXT, dt_mov TEXT, vl_item TEXT, cod_pis TEXT, cod_cofins TEXT);
CREATE INDEX IF NOT EXISTS idx_movimento_cnpj_competencia ON bem_movimento(cnpj, dt_mov);
CREATE TABLE IF NOT EXISTS vinculo_bem_nfe (cnpj TEXT, chave_nfe TEXT, cod_item TEXT);
CREATE INDEX IF NOT EXISTS idx_vinculo_chave ON vinculo_bem_nfe(cnpj, chave_nfe);
CREATE TABLE IF NOT EXISTS nota_entrada (cnpj TEXT, chave_nfe TEXT, cod_mod TEXT, cod_sit TEXT, vl_tot TEXT, vl_icms TEXT);
CREATE TABLE IF NOT EXISTS nota_entrada_item (cnpj TEXT, chave_nfe TEXT, num_item INTEGER, cod_prod TEXT, ncm TEXT, cfop TEXT, qtd TEXT, vl_item TEXT, vl_icms TEXT, PRIMARY KEY(cnpj, chave_nfe, num_item));
```

> **`vl_*` em `TEXT`**: tudo monetário como string para preservar
> precisão; a conversão para `Decimal` acontece no `application/` ao
> carregar para o domínio.

## API exposta

- `POST /api/v1/sped/arquivos/{arquivo_id}/processar` (rota interna;
  invocada pelo worker via HTTP): parseia o arquivo do MinIO e grava no
  SQLite do CNPJ. Retorna `202 Accepted` com `versao_final: int`.
- `GET /api/v1/sped/{cnpj}/bens?competencia=AAAA-MM` (para debug/dashboard):
  lista os bens cadastrados e suas movimentações.

## Performance

- **Batch insert**: agrupar 1.000–5.000 linhas e inserir com `executemany`.
  Em SQLite, executar dentro de **uma** transação.
- **Sem materializar**: nunca `df = [parse(line) for line in arquivo]`.
- Limite de memória do serviço: **1 GB** (ajustável no `docker-compose`).

## Casos de borda (obrigatórios nos testes)

1. Arquivo com 5 anos e 300 MB processado em < 30 s sem estourar memória.
2. Registro `|X999|` (desconhecido) → `SpedRegistroDesconhecido`.
3. Linha com número errado de pipes → `SpedFormatoInvalido`.
4. `G130` com chave de 43 dígitos (DV inválido) → `CHAVE_INVALIDA` (registrada
   mas não bloqueia o parse).
5. CNPJ do `0000` difere do CNPJ do path → `CNPJ_NAO_CONFERE`.
6. Duas movimentações `IM` no mesmo dia no mesmo bem → ambas persistem
   (ordem cronológica preservada).
7. Concorrência no mesmo CNPJ: o worker detém o lock por CNPJ; o
   `sped-service` confere o `X-Trace-Id` recebido.

## Critérios de aceite

- `test_deve_parsear_um_sped_de_5_anos_sem_estourar_memoria` passa.
- `test_deve_recusar_registro_desconhecido` passa.
- Falsos positivos (`SpedFormatoInvalido`) **nunca** silenciosos.
- Cobertura ≥ 80% em `domain/` e `application/`.
