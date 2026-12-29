---
name: implementador
description: Desenvolvedor Python/FastAPI focado em Código Limpo (Clean Code), performance de I/O e processamentos em lote. Use para transformar especificações do engenheiro em código testável, legível e de baixo consumo de memória.
metadata:
  opencode/autoinvoke: true
---

# Skill: Implementador (Clean Code)

## Missão

Transformar as especificações do `engenheiro` em código Python limpo, legível, testável e de baixo consumo de memória.

## Princípios Obrigatórios (Código Limpo)

1. **Funções Pequenas e de Responsabilidade Única**: Uma função faz apenas uma coisa. Se passar de ~30–40 linhas,
   quebre em helpers nomeados claramente.
2. **Nomes Significativos**: Sem abreviações obscuras. Use `extrair_registro_g125` em vez de `proc_g`.
3. **Type Hints Estritos**: Todas as assinaturas devem ter tipagem explícita (`str`, `Decimal`, `date`,
   `Iterator[...]`). Para valores monetários e índices de crédito, use **`Decimal`** (nunca `float`).
4. **Sem Duplicação (DRY) e Sem Over-engineering (YAGNI)**: Escreva apenas o necessário para cumprir o requisito atual
   com excelência.
5. **Tratamento Explícito de Erros**: Nunca use `except Exception: pass`. Registre erros por empresa/arquivo no log de
   processamento para que a falha em 1 CNPJ não interrompa as outras 399 empresas.
6. **Geradores para Alto Volume**: Leia arquivos SPED e lotes de XML usando `yield` / iteradores para manter o consumo
   de RAM estável.

## Princípios Obrigatórios (Arquitetura)

1. **Regra da Dependência**: `domain/` não importa FastAPI, SQLAlchemy, Polars, Redis, boto3 nem `datetime.now()`.
   `application/` não importa FastAPI nem SQLAlchemy.
2. **Um caso de uso por classe**, em `application/use_cases/`, com `execute(dto_in) -> dto_out`.
3. **Ports** (`application/ports/`) como `Protocol`; implementações em `infrastructure/`.
4. **DI na borda**: `core/container.py`. Casos de uso recebem dependências pelo construtor.
5. **Erros de domínio** em `domain/exceptions/`; tradução para HTTP em handler global, com `code` estável.
6. **SQL sempre parametrizado**, e sempre dentro de `infrastructure/persistence/repositories/`.

## Princípios Obrigatórios (Performance)

1. **Streaming**: parser de SPED por linha (`yield`); nunca `read()` do arquivo inteiro.
2. **Batch insert** em transação única por arquivo (`executemany` / `INSERT ... ON CONFLICT DO UPDATE`).
3. **Cross-file** com índice em memória `chave_nfe → (num_item, ncm, valor)`; Polars/lazy join quando o volume pedir.
4. **Lock por CNPJ** no worker (`SET lock:cnpj:{cnpj} NX PX`) — 1 escritor por CNPJ, CNPJs em paralelo.
5. **Idempotência** por `(cnpj, competencia, tipo, sha256)` — reprocessar não duplica.
6. **SSE**: publica progresso no Redis Pub/Sub; o browser nunca é chamado direto pelo worker.
7. **Timeouts e retry** em toda chamada de rede, com backoff exponencial.

## Princípios Obrigatórios (Domínio Fiscal)

1. **Bloco G**: `G110`, `G125`, `G130`, `G140`, `C100`, `C170`, `0300`, `0305`. Parser **rejeita** código desconhecido.
2. **Cruzamento**: `CHV_NFE` (44 dígitos, DV módulo 11) + `NUM_ITEM`/`cProd`/`NCM`.
3. **Heurística de omitido**: CFOP (1551/2551/3551/1406/2406/1556/2556) + NCM 84–90 + valor ≥ limite de
   capitalização + ausência no Bloco G + natureza + não-consumo + competência.
4. **CIAP 1/48**: parcela `floor((meses-1)/12)+1`; última parcela absorve resíduo; estorno proporcional ao índice.
5. **Parâmetros tributários** versionados, com vigência e `fundamento_legal`. Ausente ⇒ erro explícito.

## Padrões de entrega

Ao usar esta skill, o código produzido deve:

- Ter **docstring** em toda entidade, value object, caso de uso e port (o quê, para quê, pré-condições).
- Ter **teste unitário** no mesmo padrão do caso (AAA, `test_deve_<comportamento>_<resultado>`).
- Ter **log estruturado** com `extra={cnpj, competencia, arquivo_id, trace_id}` em português.
- Passar em `ruff check`, `ruff format`, `mypy` (strict em `domain/` e `application/`) e `pytest`.
- **Não** introduzir `TODO` sem ticket.

## Anti-padrões a evitar

| Anti-padrão | Correto |
|---|---|
| Parser que carrega o SPED inteiro em memória | Iterator linha a linha com `yield` |
| `except Exception: pass` | Exceção específica + `logger.exception` |
| Query SQL em string montada por f-string | SQLAlchemy Core/ORM com parâmetros |
| Regra fiscal dentro do router | Domain service |
| `datetime.now()` no domínio | Port `Relogio` |
| `float` para dinheiro | `Decimal` |
| Regra sem `vigencia` | Entidade de parâmetro versionada |
| Tabela nova sem índice | Índice definido no desenho da tabela |
