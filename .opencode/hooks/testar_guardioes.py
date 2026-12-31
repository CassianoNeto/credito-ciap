#!/usr/bin/env python3
"""Testa os guardioes do Credito-CIAP (nao faz parte do produto)."""
import json
import os
import subprocess
import tempfile
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOOKS = os.path.join(RAIZ, ".opencode", "hooks")
TMP = os.path.join(RAIZ, "aprendizado")


def roda(script, payload):
    env = dict(os.environ)
    env["CLAUDE_PROJECT_DIR"] = RAIZ
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run(
        [sys.executable, os.path.join(HOOKS, script)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
    )
    return r.returncode, (r.stderr or r.stdout or "").strip().replace("\n", " | ")


def guarda(casos, esperado):
    print("=== guarda.py (esperado exit=%d) ===" % esperado)
    for rotulo, payload in casos:
        cod, msg = roda("guarda.py", payload)
        marca = "OK " if cod == esperado else "!! "
        print("%s%-22s exit=%d :: %s" % (marca, rotulo, cod, msg[:110]))
    print()


def encoding(casos, esperado):
    print("=== encoding.py (esperado exit=%d) ===" % esperado)
    for rotulo, payload in casos:
        cod, msg = roda("encoding.py", payload)
        marca = "OK " if cod == esperado else "!! "
        print("%s%-22s exit=%d :: %s" % (marca, rotulo, cod, msg[:130]))
    print()


def testar():
    print("=== testar.py ===")
    cod, msg = roda("testar.py", {"stop_hook_active": False})
    print("%ssem mudanca de codigo exit=%d :: %s" % ("OK " if cod == 0 else "!! ", cod, msg[:110]))

    quebrado = os.path.join(RAIZ, "services", "companies-service", "tests", "unit", "test_zz_guardiao.py")
    with open(quebrado, "w", encoding="utf-8") as f:
        f.write("def test_quebrado():\n    assert False\n")
    try:
        cod, msg = roda("testar.py", {"stop_hook_active": False})
        print("%scom teste quebrando  exit=%d :: %s" % ("OK " if cod == 2 else "!! ", cod, msg[:150]))
    finally:
        os.remove(quebrado)
    print()


def cenario_encoding():
    os.makedirs(TMP, exist_ok=True)
    alvo = os.path.join(TMP, "_demo_cp1252.txt")
    with open(alvo, "wb") as f:
        f.write("caf\xe9 com acentos em windows-1252\n".encode("cp1252"))
    antes_cp1252 = {"utf8": False, "bom": False}
    antes_utf8 = {"utf8": True, "bom": False}
    antes_bom = {"utf8": True, "bom": True}

    with open(alvo, "w", encoding="utf-8") as f:
        f.write("café com acentos em utf-8\n")

    encoding([
        ("cp1252 -> utf-8", {"tool_input": {"file_path": alvo, "encoding_antes": antes_cp1252}}),
        ("BOM removido", {"tool_input": {"file_path": alvo, "encoding_antes": antes_bom}}),
    ], 2)
    encoding([
        ("utf-8 -> utf-8", {"tool_input": {"file_path": alvo, "encoding_antes": antes_utf8}}),
        ("arquivo .md normal", {"tool_input": {"file_path": os.path.join(RAIZ, "AGENTS.md"),
                                               "encoding_antes": antes_utf8}}),
    ], 0)

    os.remove(alvo)


def autorizacao_push():
    """O push so passa com autorizacao explicita do USUARIO (uso unico)."""
    print("=== autorizacao de push ===")
    token = os.path.join(tempfile.gettempdir(), "credito-ciap-push-autorizado")
    push = {"tool_input": {"command": "git push origin main"}}
    bloco = ("publicar", {"tool_input": {"command": "git push origin main"}})

    def token_existe():
        return os.path.exists(token)

    for rotulo, prompt, deve_autorizar in [
        ("pedido direto", "pode fazer o push", True),
        ("imperativo", "faz o push das alteracoes", True),
        ("pergunta", "como faco o push?", False),
        ("metadiscussao", "preciso que um agente seja capaz de fazer o push", False),
    ]:
        if token_existe():
            os.remove(token)
        cod, msg = roda("autorizar_push.py", {"prompt": prompt})
        ok = token_existe() == deve_autorizar
        print("%s%-16s token=%-5s :: %s" % ("OK " if ok else "!! ", rotulo,
                                           token_existe(), msg[:90]))
    os.remove(token) if token_existe() else None

    cod, msg = roda("guarda.py", push)
    print("%s%-16s exit=%d :: %s" % ("OK " if cod == 2 else "!! ", "sem autorizacao", cod, msg[:90]))

    roda("autorizar_push.py", {"prompt": "pode fazer o push"})
    cod, msg = roda("guarda.py", push)
    print("%s%-16s exit=%d :: %s" % ("OK " if cod == 0 else "!! ", "com autorizacao", cod, msg[:90]))
    print("%s%-16s token consumido=%s" % ("OK " if not token_existe() else "!! ",
                                         "uso unico", not token_existe()))
    print()


if __name__ == "__main__":
    guarda([
        ("editar .sqlite", {"tool_input": {"file_path": "services/companies-service/data/x.sqlite"}}),
        ("editar .pem", {"tool_input": {"file_path": "infra/qualquer.pem"}}),
        ("publicar", {"tool_input": {"command": "git push origin main"}}),
        ("remover volumes", {"tool_input": {"command": "docker compose down -v"}}),
        ("sql direto", {"tool_input": {"command": "sqlite3 x.db delete from t"}}),
        ("limpeza total", {"tool_input": {"command": "make clean"}}),
        ("apagar .db", {"tool_input": {"command": "rm -f a.db"}}),
    ], 2)
    guarda([
        ("editar .py normal", {"tool_input": {"file_path": "services/credit-service/domain/x.py"}}),
        ("git status", {"tool_input": {"command": "git status"}}),
        ("pytest", {"tool_input": {"command": "python -m pytest -q"}}),
    ], 0)
    autorizacao_push()
    cenario_encoding()
    testar()

