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
  const bruto = res.stdout ?? res.stderr ?? ""
  return (typeof bruto === "string" ? bruto : bruto.toString("utf-8")).trim()
}

function mensagem(res: ReturnType<typeof spawnSync>, padrao: string) {
  return texto(res) || padrao
}

export default Plugin.define({
  id: "ciap-aprendizado",
  async setup(ctx) {
    const cwd = ctx.location?.directory || process.cwd()

    // 1) Lembrete: as licoes entram no contexto de toda chamada de modelo.
    await ctx.session.hook("context", (event) => {
      const res = rodarHook("lembrar.py", {}, cwd)
      if (res.status === 0 && texto(res)) {
        event.system.push({ type: "text", text: texto(res) })
      }
    })

    // 2) Correcao do usuario: a correcao e o sinal mais forte de erro.
    await ctx.session.hook("prompt", (event) => {
      const texto = event.prompt.text
      if (!texto) return
      rodarHook("diario.py", { hook_event_name: "UserPromptSubmit", prompt: texto }, cwd)
    })

    // 3) Falha de tool: so entra no diario; quem decide se vira licao e o aprendiz.
    await ctx.tool.hook("execute.after", (event) => {
      if (event.status !== "error") return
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
