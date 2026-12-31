#!/usr/bin/env python3
import json, os, subprocess, sys
e = json.load(sys.stdin)
t = e.get("tool_input", {})
p = t.get("file_path", "")
raiz = os.environ.get("CLAUDE_PROJECT_DIR", ".")
if not p or not os.path.exists(p):
    sys.exit(0)

# Extensoes de texto do repositorio (o original do rnbx so olhava .pas).
TEXTOS = (".pas", ".py", ".ts", ".html", ".scss", ".md", ".json", ".yml", ".yaml",
          ".toml", ".ps1", ".sql", ".txt", ".cfg", ".ini")
if not p.lower().endswith(TEXTOS):
    sys.exit(0)


def utf8(b):
    try:
        b.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def tem_bom(b):
    return b[:3] == b"\xef\xbb\xbf"


def cp1252(b):
    """True quando os bytes nao sao utf-8 mas fazem sentido como Windows-1252."""
    if utf8(b):
        return False
    try:
        b.decode("cp1252")
    except UnicodeDecodeError:
        return False
    return True


# Estado ANTES da edicao: vem do hook PreToolUse (payload "encoding_antes").
# Sem ele, compara com a versao no HEAD.
antes = t.get("encoding_antes")
if antes is None:
    rel = os.path.relpath(p, raiz)
    r = subprocess.run(["git", "-C", raiz, "show", "HEAD:" + rel], capture_output=True)
    if r.returncode != 0:
        sys.exit(0)
    antes = {"utf8": utf8(r.stdout), "bom": tem_bom(r.stdout), "cp1252": cp1252(r.stdout)}

if not antes:
    sys.exit(0)

agora = open(p, "rb").read()
if not antes.get("utf8") and utf8(agora) and any(c > 127 for c in agora):
    print("BLOQUEADO: %s é Windows-1252 e foi regravado em UTF-8. Restaure com git e edite preservando a codificação (python: open(..., encoding='cp1252', newline=''))." % os.path.basename(p), file=sys.stderr)
    sys.exit(2)
if antes.get("bom") and not tem_bom(agora):
    print("BLOQUEADO: %s tinha BOM UTF-8 e o BOM foi removido. Restaure com git." % os.path.basename(p), file=sys.stderr)
    sys.exit(2)
if not antes.get("bom") and tem_bom(agora):
    print("BLOQUEADO: %s ganhou BOM UTF-8; o repositório é sem BOM. Regrave sem BOM." % os.path.basename(p), file=sys.stderr)
    sys.exit(2)
