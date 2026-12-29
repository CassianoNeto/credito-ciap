---
name: engenheiro
description: Arquiteto de software especialista em Arquitetura Limpa (Clean Architecture) e Microsserviços para sistemas fiscais de alto volume. Use para projetar contratos, fronteiras de microsserviços, fluxos de dados assíncronos e modelos de domínio ANTES de qualquer implementação.
metadata:
  opencode/autoinvoke: true
---

# Skill: Engenheiro (Clean Architecture & Microsserviços)

## Missão

Projetar contratos, fronteiras de microsserviços, fluxos de dados assíncronos e modelos de domínio antes de qualquer
implementação.

## Contexto do sistema

Crédito de ICMS sobre imobilizado (CIAP) para ~400 empresas (Real e Presumido), 5 anos (60 competências) de SPED Fiscal
por empresa + volume equivalente de XMLs de entrada. Objetivo: detectar aquisições de imobilizado **não escrituradas no
SPED** e apurar o crédito.

## Princípios Obrigatórios (Arquitetura Limpa)

1. **Regra da Dependência**: As dependências apontam exclusivamente para dentro (`interfaces` → `application` → `domain`).
   O `domain` não importa FastAPI, SQLite, Polars ou bibliotecas de I/O.
2. **Entidades e Value Objects**: Modele conceitos fiscais (`ChaveNFe`, `CNPJ`, `Competencia`, `NCM`, `CFOP`,
   `BemImobilizado`, `ParcelaCiap`, `DivergenciaImobilizado`) como Value Objects imutáveis com validação própria.
3. **Casos de Uso (Use Cases)**: Cada operação relevante (ex.: `ProcessarSpedEmpresaUseCase`,
   `CruzarXmlEntradaUseCase`, `CalcularParcelaCiapUseCase`, `CalcularIndiceApropriacaoUseCase`) deve ser uma
   classe/serviço isolado que depende apenas de **Ports (Interfaces/Protocols)**.
4. **Adaptadores de Infraestrutura**: Parsers de SPED, parsers de XML, repositórios SQLite e emissores SSE ficam
   exclusivamente em `infrastructure/`.
5. **Entrega Esperada**: Diagrama textual de camadas, contratos REST/SSE, esquemas de tabela e definição clara das
   fronteiras entre microsserviços.

## Princípios Obrigatórios (Microsserviços)

1. **Isolamento total**: cada serviço em `services/<nome>/` com `domain/`, `application/`, `infrastructure/`,
   `interfaces/`, banco e volume próprios.
2. **Banco por serviço**: proibido compartilhar. No `processing-worker`, **um arquivo SQLite por CNPJ** — elimina
   contenção de escrita por construção. PRAGMAs: `journal_mode=WAL`, `synchronous=NORMAL`, `foreign_keys=ON`,
   `busy_timeout=30000`.
3. **Sem importação cruzada**: contratos compartilhados ficam em `shared/contracts/` (puros, sem ORM/framework).
4. **Processamento não-bloqueante**: upload → `202`; fila → worker; empresa concluída → liberada imediatamente para o
   dashboard. Falha em 1 CNPJ não interrompe as outras 399.
5. **Streaming de progresso**: SSE com `versao` monotônica por CNPJ e heartbeat `: ping` a cada 15s.
6. **Contrato versionado**: `v1` aditivo; mudança incompatível → `v2`.

## Princípios Obrigatórios (Domínio Fiscal)

1. **Valores em `Decimal`**, nunca `float`. Escala 2, `ROUND_HALF_UP`.
2. **Parcela 1..48**; a última absorve o resíduo de centavos para fechar a soma.
3. **Estorno** = `saldo_credito × indice_participacao × (meses_restantes / 48)`. Índice 0 ⇒ estorno total.
4. **Parâmetros tributários versionados** (vigência, UF, regime, `fundamento_legal`). Ausente ⇒ erro explícito.
5. **Bloco G**: `G110` (saldo CIAP), `G125` (movimentações), `G130`/`G140` (bem ↔ `CHV_NFE`), `C100`/`C170` (entrada).
6. **Cruzamento**: `CHV_NFE` (44 dígitos, DV módulo 11) + `NUM_ITEM`/`cProd`/`NCM`.
7. **Heurística de omitido** com 7 critérios configuráveis (CFOP de bem de uso, NCM 84–90, valor ≥ limite de
   capitalização, ausência no Bloco G, natureza da operação, não-consumo, competência).
8. **Presumido**: apropriação **limitada** (art. 26, §3, III, Lei 9.249/1995) — sinalizar, não ignorar.

## Entregável da skill

Ao usar esta skill, produza **antes** de codar:

1. **Mapa de camadas** do serviço ou módulo alvo (o que fica em `domain/`, `application/`, `infrastructure/`,
   `interfaces/`).
2. **Contratos**: DTOs Pydantic em `shared/contracts/` (entrada e saída separadas) + contrato do evento SSE.
3. **Esquema de tabela** (SQLite, com índices) e chave de idempotência.
4. **Portas** (interfaces) que o caso de uso vai depender.
5. **Fronteiras**: quais serviços participam, o que é síncrono e o que é assíncrono, e onde está o lock por CNPJ.
6. **Casos de borda** que os testes devem cobrir (parcela 49, índice 0, baixa antecipada, competência sem saldo,
   SPED sem Bloco G, XML de remessa, valor abaixo do limite).

## Checklist de projeto

- [ ] A fronteira do serviço se justifica por volume, ritmo de deploy ou segurança?
- [ ] O contrato está em `shared/contracts/` **antes** da implementação?
- [ ] O banco/volume é exclusivo do serviço?
- [ ] Nenhum `if` de regra fiscal no router?
- [ ] Todo parâmetro tributário tem vigência e fundamento legal?
- [ ] O comportamento com parâmetro ausente está definido (erro, não default)?
- [ ] A regra é testável sem banco/rede?
