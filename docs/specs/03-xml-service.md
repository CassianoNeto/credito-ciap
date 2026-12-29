# Spec 03 — XML Service

## Objetivo

Parsear **NF-e** (`nfeProc` / `NFe`), **NFS-e** (modelo nacional ou municipal
— suportar pelo menos o modelo nacional `NFSe`) e **CT-e** (`CTe`), gravando
em SQLite por CNPJ os itens de entrada relevantes para o cruzamento:

- Cabeçalho (chave, CNPJ emitente, UF, data, valor total, ICMS).
- Itens (nItem, cProd, NCM, CFOP, qCom, vUnCom, vProd, vICMS).

## Contratos

```python
# shared/contracts/xml/nota.py (já existe, estender)

class NotaFiscal(BaseModel):
    chave: ChaveNfe              # 44 dígitos, DV validado
    cnpj_emitente: CnpjTexto
    cnpj_destinatario: CnpjTexto
    uf_emitente: str | None       # presente em NF-e/CT-e
    data_emissao: date
    valor_total: Decimal
    valor_icms: Decimal
    itens: list[ItemNota]

class ItemNota(BaseModel):
    numero: int                  # nItem (1..N)
    codigo_produto: str          # cProd
    ncm: str                     # 8 dígitos
    cfop: str                    # 4 dígitos
    quantidade: Decimal
    valor_unitario: Decimal
    valor_total: Decimal         # vProd
    valor_icms: Decimal          # vICMS
```

## Fronteira e camadas

```
interfaces/http/routers/xml.py        (POST /api/v1/xml/notas/{id}/processar)
   │
application/use_cases/parsear_xml.py  (orquestra: baixar do MinIO, parsear, persistir)
   ├─ application/services/parsers/
   │     parser_nfe.py    (lxml, XMLSchema validation quando disponível)
   │     parser_nfse.py
   │     parser_cte.py
   └─ infrastructure/persistence/sqlite_nota_repository.py
```

## Regras do parser

- **Streaming**: `lxml.iterparse` para arquivos grandes; libera elementos
  após extrair os campos (memória constante).
- **Validação de DV da chave** (`ChaveNfe`): módulo 11; inválido →
  `CHAVE_INVALIDA`, registrada mas não bloqueia.
- **Namespace**: NF-e e CT-e usam namespace `http://www.portalfiscal.inf.br/*`;
  o parser normaliza antes da extração.
- **NFS-e nacional** (modelo `NFSe`): XML mais simples; mapa de campos
  diferente — manter um parser dedicado.
- **Nota cancelada** (`<cSit>` = `02`): persistir com `situacao="CANCELADA"`
  para o cruzamento saber desconsiderar.
- **Sem schema XSD obrigatório no MVP**: validação de estrutura via
  `iterparse` é suficiente; XSD é uma otimização futura.
- **Schema desconhecido** (tag raiz não reconhecida): `XmlSchemaDesconhecido`.

## Layout da tabela

```sql
CREATE TABLE IF NOT EXISTS nota_entrada_xml (
    cnpj TEXT,
    chave TEXT,
    cnpj_emitente TEXT,
    uf_emitente TEXT,
    data_emissao TEXT,
    valor_total TEXT,
    valor_icms TEXT,
    situacao TEXT,
    tipo TEXT,                  -- NFE | NFSE | CTE
    PRIMARY KEY(cnpj, chave)
);
CREATE TABLE IF NOT EXISTS nota_entrada_xml_item (
    cnpj TEXT, chave TEXT, numero INTEGER,
    cod_produto TEXT, ncm TEXT, cfop TEXT,
    quantidade TEXT, valor_unitario TEXT, valor_total TEXT, valor_icms TEXT,
    PRIMARY KEY(cnpj, chave, numero)
);
CREATE INDEX IF NOT EXISTS idx_xml_chave ON nota_entrada_xml_item(cnpj, chave);
CREATE INDEX IF NOT EXISTS idx_xml_ncm ON nota_entrada_xml_item(cnpj, ncm);
```

## Casos de borda (obrigatórios nos testes)

1. NF-e com 500 itens processada em < 200 ms com RSS < 100 MB.
2. Chave com DV inválido → `CHAVE_INVALIDA` (registrada, parse continua).
3. Tag raiz `<root>` desconhecida → `XmlSchemaDesconhecido`.
4. NF-e cancelada (`<cSit>02</cSit>`): persistida com `situacao=CANCELADA`.
5. Item sem `vICMS` (não tributado): campo vazio, **nunca** `0` mudo.
6. CFOP desconhecido (4 dígitos válidos mas fora da lista) → aceito como
   literal; o `matching-service` é quem decide se é bem de uso.
7. NCM ausente em alguns itens: persiste `""` (string vazia); matching
   trata como "inconclusivo" (heurística 6 não dispara).

## Critérios de aceite

- `test_deve_parsear_nfe_com_500_itens_sem_estourar_memoria` passa.
- `test_deve_rejeitar_esquema_desconhecido` passa.
- Decimais preservados com exatidão (sem `float` em nenhum ponto).
- Cobertura ≥ 80% em `domain/` e `application/`.
