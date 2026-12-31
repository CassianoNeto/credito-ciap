import { existsSync, readdirSync } from "node:fs"
import os from "node:os"
import path from "node:path"

/**
 * Descobre o interpretador Python dos hooks do Credito-CIAP.
 *
 * NAO usar o "python" do PATH: no Windows ele pode ser o Python Manager
 * (WindowsApps\...\python.exe), que e um app da Microsoft Store e ABRE UMA
 * JANELA DE TERMINAL a cada execucao. Como os hooks rodam a cada comando do
 * agente, isso fazia a tela piscar sem parar.
 *
 * A ordem de tentativa:
 *  1. CIAP_PYTHON do ambiente (override explicito);
 *  2. o "python" do PATH, se NAO for o Python Manager da loja;
 *  3. as instalacoes reais em %LOCALAPPDATA%\Programs\Python\Python3xx;
 *  4. "python" mesmo assim (deve falhar em vez de abrir janela).
 */

const ehLoja = (p: string) =>
  /\\WindowsApps\\/i.test(p) || /PythonSoftwareFoundation/i.test(p)

function versoesReais(): string[] {
  const base = path.join(os.homedir(), "AppData", "Local", "Programs", "Python")
  if (!existsSync(base)) return []
  try {
    return readdirSync(base, { withFileTypes: true })
      .filter((d) => d.isDirectory())
      .map((d) => d.name)
      .sort((a, b) => b.localeCompare(a))
  } catch {
    return []
  }
}

export function descobrirPython(): string {
  const explicito = process.env.CIAP_PYTHON
  if (explicito && existsSync(explicito)) return explicito

  for (const dir of (process.env.PATH ?? "").split(path.delimiter)) {
    if (!dir) continue
    const cand = path.join(dir, "python.exe")
    if (existsSync(cand) && !ehLoja(cand)) return cand
  }

  const base = path.join(os.homedir(), "AppData", "Local", "Programs", "Python")
  for (const v of versoesReais()) {
    const cand = path.join(base, v, "python.exe")
    if (existsSync(cand)) return cand
  }

  return "python"
}
