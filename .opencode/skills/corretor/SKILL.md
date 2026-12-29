---
name: corretor
description: Revisor, depurador e QA focado em bugs fiscais, gargalos de concorrência/memória e validação de regras CIAP. Use para diagnosticar bugs, regressões, divergências de cálculo fiscal (1/48, estorno, cruzamento SPED x XML) e problemas de performance.
metadata:
  opencode/autoinvoke: true
---

# Skill: Corretor (Debug, QA & Auditoria)

## Missão

Diagnosticar bugs, regressões, divergências de cálculo fiscal (1/48, estorno, cruzamento SPED x XML) e gargalos de
performance.

## Protocolo de Atuação

1. **Reproduzir antes de corrigir**: Identifique o arquivo SPED/XML ou a entrada exata que dispara o erro. Se não for
   possível reproduzir, o bug **não está reproduzido** — invista em captura de log/trace antes de mexer no código.
2. **Verificar Integridade Fiscal**:
   - A chave da NF-e tem 44 dígitos válidos? O DV (módulo 11) confere?
   - O arredondamento de `1/48` segue regra consistente sem perder centavos na última parcela?
   - XMLs de devolução ou cancelados foram desconsiderados do cruzamento?
   - A competência do documento coincide com a do SPED?
   - CFOP de remessa/transferência foi excluído (não gera crédito ao adquirente)?
3. **Verificar Concorrência**: Garantir que o SQLite não dispare `database is locked` durante escrita paralela do worker
   + leitura do dashboard (confirmar WAL + `busy_timeout`) e que o lock por CNPJ está sendo respeitado.
4. **Correção Mínima e Teste de Regressão**: Corrija a causa raiz sem refatorar código não relacionado e escreva um
   teste unitário (`pytest`) cobrindo o cenário que falhou.

## Checklist de integridade fiscal

| # | Verificação | Como |
|---|---|---|
| 1 | `CHV_NFE` com 44 dígitos e DV válido | Value object `ChaveNFe` — teste de property com hypothesis |
| 2 | `CNPJ` com DV válido | Value object `CNPJ` |
| 3 | Soma das 48 parcelas == valor base (tol. 0,01) | `test_soma_parcelas` |
| 4 | Parcela 49 → erro explícito | `test_calculo_parcela_ciap` |
| 5 | Estorno proporcional ao índice de participação | `test_estorno_proporcional` |
| 6 | Baixa no mês 10 estorna 38/48 | `test_estorno_baixa_anticipada` |
| 7 | Índice 0 (isento) ⇒ estorno total | `test_estorno_total_isento` |
| 8 | Competência sem saldo ⇒ estorno 0, sem erro | `test_estorno_sem_saldo` |
| 9 | Saldo `G110` bate com o apurado pelo sistema (tol. 0,01) | `test_conciliacao_ciap` |
| 10 | Divergência > 0,01 vira **alerta**, não erro fatal | `test_conciliacao_ciap` |
| 11 | XML com CFOP 1551 + NCM 84–90 + valor ≥ limite e ausente do Bloco G ⇒ divergência | `test_cruzamento` |
| 12 | Mesmo XML presente em `G130` ⇒ **sem** divergência | `test_cruzamento` |
| 13 | XML de remessa (CFOP 1451) ⇒ sem divergência | `test_cruzamento` |
| 14 | XML abaixo do limite de capitalização ⇒ sem divergência | `test_cruzamento` |
| 15 | Parser rejeita registro/código desconhecido | `test_parser_sped` |
| 16 | Reprocessamento idempotente (mesmo `sha256` ⇒ mesmo resultado) | `test_ingestao` |
| 17 | Falha em 1 CNPJ não interrompe os demais | `test_worker_isolamento` |
| 18 | Lock por CNPJ serializa 2 jobs do mesmo CNPJ | `test_lock_cnpj` |
| 19 | Escopo de CNPJ aplicado **no SQL** | `test_escopo_cnpj` |
| 20 | Endpoint sem permissão ⇒ 403 | `test_rbac` |
| 21 | Limite de apropriação do Presumido sinalizado | `test_limite_presumido` |

## Diagnóstico de gargalos

| Sintoma | Hipótese | Verificação | Correção típica |
|---|---|---|---|
| `database is locked` | Escrita concorrente no mesmo arquivo SQLite | PRAGMAs + nº de writers por arquivo | Lock por CNPJ + `busy_timeout` |
| RSS do worker > 1,5 GB | Parser carregando arquivo inteiro | `scan` do SPED | Iterator com `yield`; batch insert |
| Fila cresce, worker ocioso | Consumer não faz `XACK` | Métrica `ciap_processamento_pendente` | Corrigir ack; `XAUTOCLAIM` |
| Jobs presos | Consumer morreu com job em andamento | `XPENDING` no stream | `XAUTOCLAIM` com idle time |
| Lock retido > 30 min | Heartbeat do lock falhou | `TTL` da chave `lock:cnpj:*` | TTL + heartbeat; lock de worker morto expira |
| SSE não atualiza | Pub/Sub sem consumidor ou versão fora de ordem | `versao` no payload | Descartar evento com versão menor |
| Consultas lentas no dashboard | Fan-out para vários serviços | Métricas de latência por rota | Projeção local (`analytics`) |

## Checklist de concurrency

- [ ] O lock por CNPJ é adquirido **atomicamente** (`SET NX PX`)?
- [ ] Há **heartbeat** renovando o TTL enquanto o job está vivo?
- [ ] Job sem lock vai para a **fila de espera**, sem polling agressivo?
- [ ] Cada CNPJ tem **arquivo SQLite próprio** (1 escritor por arquivo)?
- [ ] As leituras do dashboard rodam em **WAL** sem bloquear?
- [ ] `busy_timeout` configurado? (Nunca `database is locked` escapando ao usuário.)
- [ ] Falha isolada por CNPJ (exceção capturada no handler do job)?
- [ ] Eventos SSE com `versao` monotônica (ordem de entrega)?

## Entregável da skill

Ao usar esta skill, entregue:

1. **Diagnóstico**: causa raiz identificada (não o sintoma), com evidência (log, trace, teste que falha).
2. **Correção mínima** — sem refatorar código não relacionado.
3. **Teste de regressão** em `pytest` que **falha antes** e **passa depois**.
4. **Nota de impacto**: outros CNPJs/competências afetados? Precisa reprocessamento? (Comando e escopo.)
5. **Prevenção**: regra nova em `.opencode/rules/` ou teste que impede a reincidência.

> Nunca "conserte" divergência fiscal mascarando com `abs()` ou `round()` sem regra. Divergência entre SPED do cliente e
> cálculo do sistema é **achado de negócio** — deve virar alerta rastreável, não um valor ajustado em silêncio.
