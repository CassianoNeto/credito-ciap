#!/usr/bin/env python3
import json, os, subprocess, sys
e = json.load(sys.stdin)
raiz = os.environ.get("CLAUDE_PROJECT_DIR", ".")
rodar = os.path.join(raiz, "testes", "rodar.sh")

# O rnbx roda "testes/rodar.sh"; aqui o equivalente e o pytest dos servicos.
# Ordem: script do projeto -> CIAP_TEST_CMD -> pytest dos servicos com teste.
if os.path.exists(rodar):
    comando = [rodar]
elif os.environ.get("CIAP_TEST_CMD", "").strip():
    comando = [os.environ["CIAP_TEST_CMD"]]
else:
    comando = None

mudou = subprocess.run(["git", "-C", raiz, "status", "--porcelain", "src"], capture_output=True, text=True).stdout.strip()
if not mudou:
    mudou = subprocess.run(
        ["git", "-C", raiz, "status", "--porcelain", "--", "services", "shared", "frontend/src"],
        capture_output=True, text=True).stdout.strip()
if e.get("stop_hook_active") or not mudou:
    sys.exit(0)


def servicos_com_teste(base):
    achados = []
    if not os.path.isdir(base):
        return achados
    for nome in sorted(os.listdir(base)):
        pasta = os.path.join(base, nome)
        if not os.path.isdir(pasta):
            continue
        for sub in ("unit", "integration"):
            d = os.path.join(pasta, "tests", sub)
            if not os.path.isdir(d):
                continue
            if any(f.startswith("test_") and f.endswith(".py") for f in os.listdir(d)):
                achados.append(nome)
                break
    return achados


saida = ""
codigo = 0
if comando is not None:
    try:
        r = subprocess.run(comando, capture_output=True, text=True, timeout=240, cwd=raiz)
        codigo, saida = r.returncode, (r.stdout or "") + (r.stderr or "")
    except (subprocess.TimeoutExpired, OSError):
        sys.exit(0)
else:
    servicos = servicos_com_teste(os.path.join(raiz, "services"))
    if not servicos:
        sys.exit(0)
    contratos = os.path.join(raiz, "shared", "contracts")
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [os.path.join(raiz, "services", servicos[0]), contratos]
    )
    for nome in servicos:
        pasta = os.path.join(raiz, "services", nome)
        env["PYTHONPATH"] = os.pathsep.join([pasta, contratos])
        try:
            r = subprocess.run(
                [sys.executable, "-m", "pytest", "-q"],
                capture_output=True, text=True, timeout=240, cwd=pasta, env=env,
            )
        except (subprocess.TimeoutExpired, OSError):
            sys.exit(0)
        saida += "--- %s ---\n%s\n%s\n" % (nome, r.stdout or "", r.stderr or "")
        if r.returncode:
            codigo = r.returncode

if codigo:
    print("Você não pode encerrar: os testes falharam.\n" + saida[-1800:], file=sys.stderr)
    sys.exit(2)
