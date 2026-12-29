/**
 * Plugin de guarda de arquitetura do Credito-CIAP.
 *
 * Intercepta edicoes e escritas de arquivos e bloqueia padroes que violam as
 * regras do projeto (Clean Architecture, isolamento entre microsservicos,
 * Clean Code e regras fiscais).
 *
 * Referencia: .opencode/rules/
 */
import { Plugin } from "@opencode/plugin"

type ToolInput = Record<string, unknown>

const FORBIDDEN_IN_DOMAIN = [
  "fastapi",
  "starlette",
  "sqlalchemy",
  "alembic",
  "redis",
  "polars",
  "boto3",
  "minio",
  "aiohttp",
  "httpx",
  "arq",
  "celery",
  "pydantic",
]

const FORBIDDEN_IN_APPLICATION = ["fastapi", "starlette", "sqlalchemy", "alembic"]

const IMPORT_CROSS_SERVICE = /(?:^|\n)\s*(?:from|import)\s+services\.[a-z_]+/g
const IMPORT_STDLIB_FUTURE = /(?:^|\n)\s*(?:from|import)\s+(datetime|uuid4|os|json)\b/
const EXCEPT_SWALLOW = /except\s+Exception\s*:\s*(?:pass|\.\.\.)/
const DATETIME_NOW = /datetime\.(?:now|utcnow)\s*\(|date\.today\s*\(/

/** Extrai o caminho do arquivo de forma tolerante a formatos diferentes de tool. */
function resolveFilePath(input: ToolInput): string | undefined {
  const candidates = ["filePath", "file_path", "path", "filename"]
  for (const key of candidates) {
    const value = input[key]
    if (typeof value === "string" && value.length > 0) return value
  }
  return undefined
}

/** Extrai o conteudo textual da edicao. */
function resolveContent(input: ToolInput): string {
  const candidates = ["newString", "new_string", "content", "text"]
  for (const key of candidates) {
    const value = input[key]
    if (typeof value === "string" && value.length > 0) return value
  }
  return ""
}

function normalize(path: string): string {
  return path.replace(/\\/g, "/")
}

function isInsideServices(path: string): boolean {
  return /(^|\/)services\//.test(path)
}

function layerOf(path: string): string | undefined {
  const match = /\/services\/[^/]+\/(domain|application|infrastructure|interfaces|core)\//.exec(path)
  return match?.[1]
}

export default Plugin.define({
  id: "ciap-arquitetura-guard",
  async setup(ctx) {
    await ctx.tool.hook("execute.before", async (event) => {
      if (event.tool !== "edit" && event.tool !== "write" && event.tool !== "patch") return

      const input = (event.input ?? {}) as ToolInput
      const rawPath = resolveFilePath(input)
      if (!rawPath) return

      const path = normalize(rawPath)
      const content = resolveContent(input)
      if (!content.trim()) return

      const problems: string[] = []
      const layer = layerOf(path)

      // --- Dependencia invertida -------------------------------------------
      if (layer === "domain") {
        const found = FORBIDDEN_IN_DOMAIN.filter((mod) =>
          new RegExp(`(?:^|\\n)\\s*(?:from|import)\\s+${mod}\\b`).test(content),
        )
        if (found.length > 0) {
          problems.push(
            `domain/ nao pode importar framework/infra: ${found.join(", ")}. ` +
              `Use ports (application/ports) e adapters (infrastructure/).`,
          )
        }
      }

      if (layer === "application") {
        const found = FORBIDDEN_IN_APPLICATION.filter((mod) =>
          new RegExp(`(?:^|\\n)\\s*(?:from|import)\\s+${mod}\\b`).test(content),
        )
        if (found.length > 0) {
          problems.push(
            `application/ nao pode importar ${found.join(", ")}. ` +
              `Casos de uso dependem apenas de domain/ e ports.`,
          )
        }
      }

      // --- Importacao cruzada entre servicos --------------------------------
      if (isInsideServices(path) && IMPORT_CROSS_SERVICE.test(content)) {
        problems.push(
          "Importacao cruzada de servico proibida. " +
            "Compartilhe apenas contratos em shared/contracts/ e use cliente HTTP.",
        )
      }
      IMPORT_CROSS_SERVICE.lastIndex = 0

      // --- Domain deterministico --------------------------------------------
      if (layer === "domain" && DATETIME_NOW.test(content)) {
        problems.push(
          "domain/ nao pode usar datetime.now()/date.today(). " +
            "Injete a port 'Relogio' para manter os testes deterministicos.",
        )
      }

      // --- Clean Code --------------------------------------------------------
      if (EXCEPT_SWALLOW.test(content)) {
        problems.push(
          "'except Exception: pass' proibido. Capture excecao especifica e use logger.exception().",
        )
      }

      // --- Valores monetarios ------------------------------------------------
      if (
        /\b(valor|total|preco|saldo|credito|debito|vl_[a-z_]+)\s*[:=]\s*\d+\.\d+/i.test(content) &&
        !content.includes("Decimal")
      ) {
        problems.push("Valor monetario como float detectado. Use Decimal (nunca float em calculo fiscal).")
      }

      if (problems.length > 0) {
        throw new Error(
          `[Guarda de arquitetura] Edicao bloqueada em ${path}:\n` +
            problems.map((p) => `  - ${p}`).join("\n") +
            `\n\nConsulte .opencode/rules/ (01-arquitetura-microservicos.md, 05-arquitetura-limpa.md).`,
        )
      }
    })

    // Bloqueia gravacao de artefatos de cliente (SPED/XML) e bancos no repo.
    await ctx.tool.hook("execute.before", async (event) => {
      if (event.tool !== "write") return
      const input = (event.input ?? {}) as ToolInput
      const rawPath = resolveFilePath(input)
      if (!rawPath) return
      const path = normalize(rawPath)
      if (/\.(sqlite3?|db)\s*$/.test(path) || /(^|\/)data\//.test(path)) {
        throw new Error(
          `[Guarda de dados] Gravacao bloqueada: ${path}. ` +
            `Bancos locais e arquivos de cliente (SPED/XML) nao entram no repositorio.`,
        )
      }
    })
  },
})
