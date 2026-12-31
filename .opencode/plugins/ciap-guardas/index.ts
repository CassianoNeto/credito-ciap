import { Plugin } from "@opencode/plugin"
import { spawnSync } from "node:child_process"
import { existsSync, readFileSync } from "node:fs"
import path from "node:path"
import { descobrirPython } from "../../lib/python.ts"

/**
 * Guardioes do Credito-CIAP (OpenCode V2).
 *
 * Regra escrita e pedido; hook e garantia. Aqui o hook e a garantia mecanica:
 *
 * - guarda.py   -> antes de editar/escrever/rodar comando: bloqueia segredos,
 *                  banco de dados, dados de cliente, `git push` e SQL direto.
 * - encoding.py -> depois de editar: bloqueia regravacao de Windows-1252 em
 *                  UTF-8 e mudanca de BOM.
 * - testar.py   -> no fim do turno: se o codigo mudou e os testes falharam,
 *                  a sessao NAO encerra: volta a mensagem para o agente.
 *
 * O `settings.json` registra os mesmos scripts no formato Claude Code; aqui
 * eles rodam pelos hooks nativos do V2 (nao existe hook "stop" no V2: o fim
 * de turno e o evento "session.execution.succeeded").
 */

const PYTHON = descobrirPython()

type Entrada = Record<string, unknown>

function caminhoDaEntrada(input: Entrada, cwd: string): string {
  for (const chave of ["filePath", "file_path", "path", "filename"]) {
    const valor = input[chave]
    if (typeof valor === "string" && valor.length > 0) {
      // o agente pode passar caminho relativo: resolve contra a raiz do projeto
      return path.isAbsolute(valor) ? valor : path.resolve(cwd, valor)
    }
  }
  return ""
}

function rodarHook(script: string, payload: unknown, cwd: string) {
  return spawnSync(PYTHON, [path.join(cwd, ".opencode", "hooks", script)], {
    input: JSON.stringify(payload),
    encoding: "utf-8",
    cwd,
    env: {
      ...process.env,
      CLAUDE_PROJECT_DIR: cwd,
      OPENCODE_PROJECT_DIR: cwd,
      PYTHONIOENCODING: "utf-8",
    },
    windowsHide: true,
  })
}

function erro(res: ReturnType<typeof spawnSync>, padrao: string) {
  const bruto = res.stderr || res.stdout || padrao
  return (typeof bruto === "string" ? bruto : bruto.toString("utf-8")).trim()
}

/** Estado de codificacao do arquivo antes da edicao, para o encoding.py. */
function estadoDeCodificacao(arquivo: string) {
  if (!arquivo || !existsSync(arquivo)) return undefined
  try {
    const bytes = readFileSync(arquivo)
    let utf8 = true
    try {
      new TextDecoder("utf-8", { fatal: true }).decode(bytes)
    } catch {
      utf8 = false
    }
    return { utf8, bom: bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf }
  } catch {
    return undefined
  }
}

export default Plugin.define({
  id: "ciap-guardas",
  async setup(ctx) {
    const cwd = ctx.location?.directory || process.cwd()
    const antesDeEdicao = new Map<string, unknown>()

    // 0) Autorizacao de publicacao: so o PROMPT DO USUARIO libera um push.
    await ctx.session.hook("prompt", (event) => {
      const texto = event.prompt.text
      if (!texto) return
      rodarHook("autorizar_push.py", { prompt: texto }, cwd)
    })

    // 1) Antes de qualquer edicao/escrita/comando: guarda.py decide.
    //    Matcher equivalente ao "Edit|Write|Bash" do settings.json.
    await ctx.tool.hook("execute.before", (event) => {
      if (!["edit", "write", "patch", "shell", "bash"].includes(event.tool)) return
      const input = (event.input ?? {}) as Entrada
      const arquivo = caminhoDaEntrada(input, cwd)

      if (arquivo && ["edit", "write", "patch"].includes(event.tool)) {
        antesDeEdicao.set(arquivo, estadoDeCodificacao(arquivo))
      }

      const res = rodarHook(
        "guarda.py",
        { tool_input: { ...input, file_path: arquivo }, tool_name: event.tool },
        cwd,
      )
      if (res.status === 2) {
        throw new Error(erro(res, "Guardiao bloqueou a operacao."))
      }
    })

    // 2) Depois de editar/escrever: encoding.py confere a codificacao.
    await ctx.tool.hook("execute.after", (event) => {
      if (event.status !== "completed") return
      if (!["edit", "write", "patch"].includes(event.tool)) return
      const input = (event.input ?? {}) as Entrada
      const arquivo = caminhoDaEntrada(input, cwd)
      if (!arquivo) return
      const estado = antesDeEdicao.get(arquivo)
      antesDeEdicao.delete(arquivo)

      const res = rodarHook(
        "encoding.py",
        { tool_input: { ...input, file_path: arquivo, encoding_antes: estado } },
        cwd,
      )
      if (res.status === 2) {
        throw new Error(erro(res, "Encoding bloqueou a edicao."))
      }
    })

    // 3) Fim do turno: testar.py impede encerrar com os testes vermelhos.
    let ultimoTurno = ""
    const controller = new AbortController()
    void (async () => {
      try {
        for await (const event of ctx.event.subscribe({
          types: ["session.execution.succeeded", "session.idle"],
          signal: controller.signal,
        })) {
          const sid = event.data?.sessionID
          if (!sid || sid === ultimoTurno) continue
          ultimoTurno = sid

          const res = rodarHook("testar.py", { stop_hook_active: false }, cwd)
          if (res.status === 2) {
            await ctx.session.prompt({
              sessionID: sid,
              text: erro(res, "Os testes falharam: voce nao pode encerrar."),
            })
          }
        }
      } catch {
        // abortado no unload do plugin
      }
    })()

    return () => controller.abort()
  },
})





