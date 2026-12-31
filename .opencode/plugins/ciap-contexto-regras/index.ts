/**
 * Plugin de contexto do Credito-CIAP.
 *
 * Injeta, no prompt do modelo, apenas as regras de `.opencode/rules/` que sao
 * relevantes para o arquivo/dominio being trabalhado. Isso mantem o contexto
 * enxuto e garante que as regras criticas do dominio fiscal (CIAP 1/48, Bloco G,
 * cruzamento SPED x XML) estejam sempre presentes.
 */
import { Plugin } from "@opencode/plugin"

const REGRAS_DOMINIO_FISCAL = `
## Regras fiscais nao-negociaveis (CIAP / SPED Fiscal / XML)

1. **Valores monetarios e percentuais SEMPRE em \`Decimal\`** — nunca \`float\`. Escala 2, ROUND_HALF_UP.
2. **Parcela do CIAP: 1..48.** Parcela n = floor((meses_decorridos - 1) / 12) + 1. A 48a parcela absorve o
   residuo de centavos para que a soma feche exatamente no valor base.
3. **Estorno proporcional na baixa**: estorno = saldo_credito_do_bem x indice_participacao x (meses_restantes / 48).
   Indice 0 (isento/não tributado) => estorno total. Competencia sem saldo => estorno 0, sem erro.
4. **Bloco G do SPED Fiscal**: G110 (saldo CIAP + coeficientes de creditamento), G125 (movimentacao do bem:
   SI, IM, IA, CI, MC, BA, AT, PE), G130/G140 (vinculo bem <-> documento fiscal via CHV_NFE),
   C100/C170 (nota de entrada com CFOP e NCM), 0300/0305 (cadastro de bens).
5. **Cruzamento SPED x XML**: chave = CHV_NFE (44 digitos, validada com DV modulo 11) + NUM_ITEM / cProd / NCM.
6. **Heuristica de imobilizado omitido no SPED** — TODOS os criterios configuraveis e versionados:
   (a) CFOP de entrada de bem de uso: 1551, 2551, 3551, 1406, 2406, 1556, 2556;
   (b) NCM de bem de uso (capitulos 84-90), lista por UF;
   (c) valor do item >= limite de capitalizacao (padrao R$ 1.200,00 - art. 15, Lei 12.973/2014) — NUNCA hardcoded;
   (d) ausencia de G125/G130 para a CHV_NFE na competencia;
   (e) natureza da operacao (remessa/transferencia nao gera credito ao adquirente);
   (f) nao e consumo (INDESC/CEST/NCM de compra para revenda);
   (g) competencia do documento = competencia do SPED.
7. **Regime Presumido**: a apropriacao do credito sobre imobilizado e LIMITADA (art. 26, §3, III, Lei 9.249/1995).
   Modele como LimiteApropriacao versionado e SINALIZE quando o saldo remanescente ultrapassar o limite.
8. **Parametros tributarios nunca sao constantes no codigo**: sempre versionados com vigencia (data, UF, regime) e
   com fundamento_legal. Parametro ausente => erro explicito, NUNCA 0 silencioso.
9. **Parser**: rejeitar registro/codigo desconhecido em vez de ignorar em silencio.
10. **Escopo temporal**: 60 competencias (5 anos) por empresa; idempotencia por (cnpj, competencia, tipo, sha256).
`.trim()

const REGRAS_ARQUITETURA = `
## Regras de arquitetura nao-negociaveis

1. **Regra de dependencia**: interfaces/ -> application/ -> domain. \`domain/\` nao importa fastapi, sqlalchemy, polars,
   redis, boto3 nem \`datetime.now()\`. \`application/\` nao importa fastapi nem sqlalchemy.
2. **Sem importacao cruzada entre servicos**. Unico compartilhamento: \`shared/contracts/\` (contratos puros).
3. **Um banco por servico** (SQLite WAL); no worker, **um arquivo por CNPJ**. Sem escrita concorrente no mesmo arquivo.
4. **Processamento nao-bloqueante**: upload responde 202; a fila processa; empresa concluida e liberada na hora.
5. **Lock por CNPJ** (Redis SET NX PX): no maximo 1 job ativo por CNPJ; CNPJs distintos em paralelo.
6. **SSE para progresso**, com \`versao\` monotonica por CNPJ e heartbeat \`: ping\` a cada 15s.
7. **Contrato antes da implementacao**. Mudanca incompativel => versao nova (v2).
8. **DI na borda** (core/container.py). Casos de uso recebem dependencias via construtor.
9. **Erros de dominio** (domain/exceptions/) traduzidos em HTTP por handler global, com \`code\` estavel.
`.trim()

const REGRAS_LIMPEZA = `
## Clean Code nao-negociavel

1. Uma funcao faz uma coisa; >~30 linhas => extraia. Guard clauses e early return; maximo 3 niveis de indentacao.
2. Nomes significativos no dominio fiscal: \`extrair_registro_g125\`, \`calcular_parcela_ciap\`, \`chave_nfe\`.
3. Type hints em toda assinatura publica. \`Decimal\` para dinheiro, \`Iterator[...]\` para streaming.
4. \`except Exception: pass\` PROIBIDO. Capture excecao especifica e use \`logger.exception()\`.
5. Comentario explica o PORQUE, nunca o QUE. TODO sempre com ticket.
6. Estruturas de dados: \`dataclass(frozen=True)\` > dicionario; \`Enum\` > string magica.
7. Dependencia externa (Relogio, GeradorId, HttpClient) via port, para teste deterministico.
8. Logs estruturados em portugues com \`extra={cnpj, competencia, trace_id}\`. Nunca logar o XML/SPED inteiro.
`.trim()

const REGRAS_FRONTEND = `
## Angular - boas praticas oficiais

1. **standalone: true** em todo componente (sem NgModule para codigo novo).
2. **ChangeDetectionStrategy.OnPush** obrigatorio em componentes de apresentacao.
3. **Signals** (\`signal()\`, \`computed()\`, \`effect()\`) para estado local; RxJS apenas para fluxos temporais (SSE).
4. **Control flow novo**: \`@if\`, \`@for\` (sempre com \`track\`), \`@switch\`, \`@defer (on viewport)\`.
5. **Lazy loading** por feature (\`loadComponent\`). Rotas em \`*.routes.ts\`.
6. **Direcao de dependencia**: features/ -> shared/ -> core/. Nunca o inverso.
7. **SSE**: \`EventSource\` nativo, recriado fora da zona Angular, com fallback para polling com backoff.
8. **UX nao-bloqueante**: permitir navegar/clicar em empresas ja Concluidas enquanto o resto processa em background.
   Estados visiveis: Na fila, Lendo SPED, Cruzando XML, Calculando CIAP, Concluida, Com alerta.
9. Sem \`any\` na fronteira HTTP; sem \`innerHTML\` sem sanitizacao; token fora de \`localStorage\`.
`.trim()

function resolveFilePath(input: Record<string, unknown>): string | undefined {
  for (const key of ["filePath", "file_path", "path", "filename"]) {
    const value = input[key]
    if (typeof value === "string" && value.length > 0) return value
  }
  return undefined
}

export default Plugin.define({
  id: "ciap-contexto-regras",
  async setup(ctx) {
    await ctx.session.hook("context", async (event) => {
      const system = event.system

      /**
       * Monta os blocos de regras para o prompt.
       *
       * Fica em funcao separada (e nao inline no hook) porque o watcher de
       * arquivo recarrega este modulo: durante o hot-reload, o hook pode rodar
       * antes das constantes de nivel de modulo estarem inicializadas. A
       * excecao propagava e derrubava a sessao inteira ("Failed to drain
       * Session"). Aqui o erro vira log e o prompt segue sem as regras
       * opcionais - perder um bloco de regra e melhor do que perder a sessao.
       */
      const montarBlocos = (): string[] => {
        // Detecta o tipo de arquivo a partir do prompt do usuario.
        const prompt = (event.messages ?? [])
          .map((m) => (m.role === "user" ? JSON.stringify(m) : ""))
          .join(" ")
          .toLowerCase()

        const blocos: string[] = []

        if (/sped|ciap|xml|cfop|ncm|chave_nfe|imobiliz|cred[it]o|fiscal/.test(prompt)) {
          blocos.push(REGRAS_DOMINIO_FISCAL)
        }
        if (/servic|microsservic|contract|contrato|api|schema|endpoint|migrat/.test(prompt)) {
          blocos.push(REGRAS_ARQUITETURA)
        }
        if (/refator|funcao|classe|test|clean|implement|codigo/.test(prompt)) {
          blocos.push(REGRAS_LIMPEZA)
        }
        if (/angular|front|componente|dashboard|template|ui|sse/.test(prompt)) {
          blocos.push(REGRAS_FRONTEND)
        }

        if (blocos.length === 0) {
          // Sem sinal especifico, injeta o nucleo: arquitetura + limpeza.
          blocos.push(REGRAS_ARQUITETURA, REGRAS_LIMPEZA)
        }
        return blocos
      }

      try {
        const blocos = montarBlocos()
        if (blocos.length > 0) {
          system.push({ type: "text", text: blocos.join("\n\n---\n\n") })
        }
      } catch (erro) {
        // Nunca derruba a sessao por causa das regras opcionais.
        console.error("[ciap-contexto-regras] falha ao montar as regras:", erro)
      }
    })
  },
})
