#!/usr/bin/env python3
import json, os, re, sys, tempfile, time
e = json.load(sys.stdin)
t = e.get("tool_input", {})
def barra(motivo):
    print("BLOQUEADO pelo guardião: " + motivo, file=sys.stderr)
    sys.exit(2)
caminho = t.get("file_path", "")
for padrao, motivo in [(r"src/comum/uConfig\.pas$", "arquivo com segredos"), (r"testes/esperado\.txt$", "comportamento congelado não se edita à mão"),
                       (r"(^|/)dados/", "banco de dados"),
                       # Credito-CIAP: segredos, banco local e dados de cliente
                       (r"\.(pem|key|p12|pfx)$", "arquivo com segredos"),
                       (r"\.sqlite3?$", "banco de dados"),
                       (r"\.db$", "banco de dados"),
                       (r"(^|/)data/", "dados de cliente e banco local")]:
    if re.search(padrao, caminho):
        barra(motivo)
cmd = t.get("command", "")

# O push e liberado por UMA autorizacao explicita do usuario (ver
# autorizar_push.py). O token vive no TEMP, expira e e de uso unico.
TOKEN_PUSH = os.path.join(tempfile.gettempdir(), "credito-ciap-push-autorizado")
TTL_PUSH = 600


def e_push(cmd):
    """True se algum comando da linha for `git push` (com opcoes antes)."""
    for parte in re.split(r"[|;&\n]", cmd):
        tokens = parte.strip().split()
        if not tokens:
            continue
        if not (tokens[0].lower() == "git" or tokens[0].lower().endswith("git.exe")):
            continue
        i = 1
        while i < len(tokens) and tokens[i].startswith("-"):
            i += 1
            if i < len(tokens) and tokens[i] in ("-C", "-c", "--git-dir", "--work-tree"):
                i += 1
        if i < len(tokens) and tokens[i].lower() == "push":
            return True
    return False


def push_autorizado():
    if not os.path.exists(TOKEN_PUSH):
        return False
    try:
        if time.time() - os.path.getmtime(TOKEN_PUSH) > TTL_PUSH:
            os.remove(TOKEN_PUSH)
            return False
    except OSError:
        return False
    return True


if e_push(cmd):
    if push_autorizado():
        try:
            os.remove(TOKEN_PUSH)  # uso unico
        except OSError:
            pass
    else:
        barra("publicar é decisão humana. Peça ao usuário: 'pode fazer o push' "
              "(autoriza uma única publicação) e tente de novo.")

for padrao, motivo in [(r"build\.sh\s+reset", "apaga o banco"), (r"\brm\b.*(dados|esperado|\.db)", "apagar dados ou o comportamento congelado"),
                       (r"(sed\s+-i|\btee\b|>|python)[^|]*uConfig\.pas", "arquivo com segredos"), (r"\b(drop\s+table|delete\s+from)\b.*erp\.db|sqlite3\s.*erp\.db", "mexer direto no banco"),
                       # Credito-CIAP
                       (r"\b(rm|rmdir|del|remove-item)\b.*(\.sqlite3?|\.db\b|/data/|\\data\\)", "apagar dados ou banco"),
                       (r"docker\s+compose\s+down\s+(-v|--volumes)", "apaga os volumes, com o banco dentro"),
                       (r"\bmake\s+clean\b", "apaga o banco e as dependências"),
                       (r"\b(drop\s+table|delete\s+from|truncate\s+table|vacuum)\b", "mexer direto no banco"),
                       (r"\bsqlite3\b\s+\S+", "mexer direto no banco"),
                       (r"\balembic\s+downgrade\b", "apaga o schema do banco")]:
    if re.search(padrao, cmd, re.I):
        barra(motivo)

