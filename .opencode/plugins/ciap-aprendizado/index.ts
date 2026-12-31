import { Plugin } from "@opencode/plugin"
import { spawnSync } from "node:child_process"
import path from "node:path"
import { descobrirPython } from "../../lib/python.ts"

/**
 * Aprendizado continuo do Credito-CIAP (OpenCode V2).
 *
 * - diario.py    -> registra correcao do usuario e falha de tool em
 *                   `aprendizado/diario/<hoje>.md` (itens `- [ ]`).
 * - lembrar.py   -> joga o texto de `aprendizado/INDICE.md` no system prompt,
 *                   no hook de contexto, para a licao valer sem abrir o arquivo.
 * - cobrar.py    -> no fim do turno, se sobrou item `- [ ]`, bloqueia e manda
 *                   a sessao delegar ao subagente `aprendiz`.
 * - publicar.py  -> abre um PR de aprendizado no GitHub (um por sessao), so com
 *                   o indice e as licoes. Sem login do `gh` ele avisa e sai
 *                   com 0: PR nunca derruba o fim de turno.
 *
 * O V2 nao tem hook "stop": o fim de turno e o evento "session.idle".
 */

// Python real (nao o Python Manager da loja, que abre janela a cada execucao).
const PYTHON = descobrirPython()

function rodarHook(script: string, payload: unknown, cwd: string) {
  const scriptPath = path.join(cwd, ".opencode", "hooks", script)
  return spawnSync(PYTHON, [scriptPath], {
    input: JSON.stringify(payload),
    encoding: "utf-8",
    cwd,
    env: {
      ...process.env,
      CLAUDE_PROJECT_DIR: cwd,
      OPENCODE_PROJECT_DIR: cwd,
      // Sem isso, o stdout/stderr dos hooks sai em cp1252 (locale do Windows) e
      // chega corrompido no prompt e na mensagem de cobranca.
      PYTHONIOENCODING: "utf-8",
    },
    // sem janela: o hook roda a cada comando e nao pode pisar na tela
    windowsHide: true,
  })
}

function texto(res: ReturnType<typeof spawnSync>): string {
  // O hook escreve a cobranca em stderr. Ler stdout primeiro devolvia "" e o
  // plugin caia sempre no texto padrao, perdendo a contagem real.
  const bruto = res.stderr || res.stdout || ""
  return (typeof bruto === "string" ? bruto : bruto.toString("utf-8")).trim()
}

function mensagem(res: ReturnType<typeof spawnSync>, padrao: string) {
  return texto(res) || padrao
}

/**
 * Diretorio da sessao, lido do Session.Info.
 *
 * O SDK devolve o diretorio em `location.directory`; aceitamos tambem
 * `directory` e o envelope `{ data: ... }` para nao depender de uma unica
 * forma de retorno.
 */
function diretorioDaSessao(info: unknown): string | undefined {
  const i = (info as { data?: unknown })?.data ?? info
  const d =
    (i as { location?: { directory?: string } })?.location?.directory ??
    (i as { directory?: string })?.directory
  return typeof d === "string" ? d : undefined
}

/** Normaliza um caminho para comparacao (resolve + barras + caixa no Windows). */
function normalizar(dir: string): string {
  const p = path.resolve(dir).replace(/[\\/]+$/, "")
  return process.platform === "win32" ? p.toLowerCase() : p
}

/** Verdadeiro quando `dir` e o diretorio do projeto ou uma subpasta dele. */
function dentroDoProjeto(dir: string, base: string): boolean {
  const d = normalizar(dir)
  const b = normalizar(base)
  return d === b || d.startsWith(b + path.sep)
}

export default Plugin.define({
  id: "ciap-aprendizado",
  async setup(ctx) {
    const cwd = ctx.location?.directory || process.cwd()

    /**
     * O evento de fim de turno (`session.idle` / `session.execution.succeeded`)
     * e global do servidor compartilhado: ele chega para sessoes de TODOS os
     * projetos que o servidor atende. Sem este filtro, o plugin acordava
     * sessoes de outros projetos com a mensagem de cobranca (foi o que
     * poluiu as conversas do EliteIA).
     */
    async function ehDesteProjeto(event: unknown, sid: string): Promise<boolean> {
      const dir = (event as { location?: { directory?: string } })?.location?.directory
      if (dir) return dentroDoProjeto(dir, cwd)
      // Evento sem location: confirma pela sessao.
      try {
        const info = await ctx.session.get({ sessionID: sid })
        const d = diretorioDaSessao(info)
        return d ? dentroDoProjeto(d, cwd) : false
      } catch {
        return false
      }
    }

    // 1) Lembrete: as licoes entram no contexto de toda chamada de modelo.
    await ctx.session.hook("context", (event) => {
      try {
        const res = rodarHook("lembrar.py", {}, cwd)
        if (res.status === 0 && texto(res)) {
          event.system.push({ type: "text", text: texto(res) })
        }
      } catch (erro) {
        // Uma excecao aqui derrubaria a sessao inteira ("Failed to drain
        // Session"). Perder a licao e melhor do que perder o trabalho.
        console.error("[ciap-aprendizado] falha ao injetar as licoes:", erro)
      }
    })

    // 2) Correcao do usuario: a correcao e o sinal mais forte de erro.
    await ctx.session.hook("prompt", (event) => {
      const texto = event.prompt.text
      if (!texto) return
      try {
        rodarHook("diario.py", { hook_event_name: "UserPromptSubmit", prompt: texto }, cwd)
      } catch (erro) {
        console.error("[ciap-aprendizado] falha ao registrar no diario:", erro)
      }
    })

    // 3) Falha de tool: so entra no diario; quem decide se vira licao e o aprendiz.
    await ctx.tool.hook("execute.after", (event) => {
      if (event.status !== "error") return
      try {
        rodarHook(
          "diario.py",
          {
            hook_event_name: "PostToolUseFailure",
            tool_name: event.tool,
            tool_input: event.input ?? {},
            error: String(event.error?.message ?? event.error),
          },
          cwd,
        )
      } catch (erro) {
        console.error("[ciap-aprendizado] falha ao registrar a falha da tool:", erro)
      }
    })

    // 4) Fim de turno: cobra o processamento do diario e publica as licoes.
    //    O V2 nao tem hook "stop": o fim de turno chega como evento.
    //    "session.execution.succeeded" e o evento desta versao; "session.idle"
    //    e o equivalente em outras versoes. Os dois sao assinados e o
    //    `ultimoTurno` evita cobrar duas vezes o mesmo turno.
    let ultimoTurno = ""
    const controller = new AbortController()
    void (async () => {
      try {
        for await (const event of ctx.event.subscribe({
          types: ["session.execution.succeeded", "session.idle"],
          signal: controller.signal,
        })) {
          const sid = event.data?.sessionID
          if (!sid) continue
          if (!(await ehDesteProjeto(event, sid))) continue
          if (sid === ultimoTurno) continue
          ultimoTurno = sid

          const res = rodarHook("cobrar.py", { stop_hook_active: false }, cwd)
          if (res.status !== 0) {
            await ctx.session.prompt({
              sessionID: sid,
              text: mensagem(res, "Ha registro(s) pendente(s) no diario."),
            })
            continue
          }
          rodarHook("publicar.py", {}, cwd)
        }
      } catch {
        // abortado no unload do plugin
      }
    })()

    return () => controller.abort()
  },
})
