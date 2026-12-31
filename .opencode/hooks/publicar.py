#!/usr/bin/env python3
"""Publica as licoes de aprendizado no GitHub (um PR por sessao).

Regras desta maquina:
  - o `gh` esta instalado mas SEM LOGIN: o hook checa `gh auth status` antes de
    tudo e, se nao estiver autenticado, imprime um aviso e sai com codigo 0.
    PR nunca derruba o fim de turno;
  - o PR leva SO o indice (`aprendizado/INDICE.md`) e as licoes
    (`aprendizado/licoes/`), nunca o diario (`aprendizado/diario/`), que fica so
    na maquina local;
  - a copia local nao e mexida: o worktree temporario e descartado no fim;
  - um PR por sessao: se ja existe um PR aberto com a mesma branch, nao abre outro.

Le o payload do hook no stdin (JSON), mas nao depende dele.
"""
import datetime
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

raiz = os.environ.get("OPENCODE_PROJECT_DIR") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()


def aviso(msg):
    print("publicar.py: " + msg, file=sys.stderr)


def rodar(cmd, cwd=None, timeout=120):
    try:
        return subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout
        )
    except FileNotFoundError:
        return None
    except subprocess.TimeoutExpired:
        return None


def main():
    indice = os.path.join(raiz, "aprendizado", "INDICE.md")
    licoes = glob.glob(os.path.join(raiz, "aprendizado", "licoes", "*.md"))
    if not os.path.exists(indice) or not licoes:
        return 0

    # 1) o gh precisa estar autenticado; se nao estiver, degrada com aviso.
    if shutil.which("gh") is None:
        aviso("`gh` nao esta instalado: licoes nao publicadas.")
        return 0
    auth = rodar(["gh", "auth", "status"])
    if auth is None:
        aviso("nao consegui rodar `gh auth status`: licoes nao publicadas.")
        return 0
    if auth.returncode != 0:
        aviso("`gh` sem login: licoes nao publicadas (rode `gh auth login`).")
        return 0

    # 2) branch e titulo do PR: um por sessao/dia.
    hoje = datetime.date.today().isoformat()
    branch = "aprendizado/%s" % hoje
    titulo = "aprendizado: licoes de %s" % hoje

    # 3) ja existe PR aberto para esta branch? nao abre outro.
    existe = rodar(
        ["gh", "pr", "list", "--head", branch, "--state", "open", "--json", "number"]
    )
    if existe is not None and existe.returncode == 0:
        try:
            if json.loads(existe.stdout or "[]"):
                aviso("ja existe PR aberto para %s: nada a publicar." % branch)
                return 0
        except ValueError:
            pass

    # 4) worktree temporario com SO o indice e as licoes (nunca o diario).
    tmp = tempfile.mkdtemp(prefix="aprendizado-pr-")
    try:
        dest = os.path.join(tmp, "aprendizado")
        os.makedirs(os.path.join(dest, "licoes"), exist_ok=True)
        shutil.copy2(indice, os.path.join(dest, "INDICE.md"))
        for l in licoes:
            shutil.copy2(l, os.path.join(dest, "licoes", os.path.basename(l)))

        # 5) branch nova a partir da HEAD atual, sem tocar na copia local.
        r = rodar(["git", "-C", tmp, "init", "-q"])
        if r is None or r.returncode != 0:
            aviso("nao consegui criar o worktree temporario: licoes nao publicadas.")
            return 0
        remote = os.environ.get("APRENDIZADO_REMOTE") or "origin"
        url = rodar(["git", "-C", raiz, "remote", "get-url", remote])
        origem = url.stdout.strip() if url is not None and url.returncode == 0 else ""
        if origem:
            rodar(["git", "-C", tmp, "remote", "add", remote, origem])
            base = rodar(["git", "-C", tmp, "ls-remote", "--heads", remote])
            tem_main = base is not None and "refs/heads/main" in (base.stdout or "")
            if tem_main:
                r = rodar(["git", "-C", tmp, "fetch", "-q", remote, "main"])
                if r is not None and r.returncode == 0:
                    r = rodar(["git", "-C", tmp, "checkout", "-q", "-b", branch, "FETCH_HEAD"])
                else:
                    r = rodar(["git", "-C", tmp, "checkout", "-q", "-b", branch])
            else:
                r = rodar(["git", "-C", tmp, "checkout", "-q", "-b", branch])
        else:
            r = rodar(["git", "-C", tmp, "checkout", "-q", "-b", branch])
        if r is None or r.returncode != 0:
            aviso("nao consegui criar a branch %s: licoes nao publicadas." % branch)
            return 0

        # 6) commit, push e PR.
        for cmd in (
            ["git", "-C", tmp, "add", "aprendizado/INDICE.md", "aprendizado/licoes"],
            ["git", "-C", tmp, "-c", "user.name=opencode-aprendizado",
             "-c", "user.email=aprendizado@localhost",
             "commit", "-q", "-m", titulo],
            ["git", "-C", tmp, "push", "-q", "-u", remote, branch],
        ):
            r = rodar(cmd)
            if r is None or r.returncode != 0:
                aviso("falha no git (%s): licoes nao publicadas." % " ".join(cmd[2:]))
                return 0

        pr = rodar(["gh", "pr", "create", "--title", titulo, "--body", corpo_pr(titulo)])
        if pr is None or pr.returncode != 0:
            aviso("`gh pr create` falhou: licoes nao publicadas.")
            return 0
        aviso("PR de aprendizado publicado: %s" % (pr.stdout or "").strip())
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def corpo_pr(titulo):
    return "\n".join(
        [
            "## " + titulo,
            "",
            "Licoes consolidateadas pelo subagente `aprendiz`.",
            "O diario nao entra no PR: ele fica so na maquina local.",
            "",
            "Revise e aprove antes de promover qualquer licao a rule, hook ou teste.",
            "",
        ]
    )


if __name__ == "__main__":
    try:
        json.load(sys.stdin)
    except Exception:
        pass
    sys.exit(main())
