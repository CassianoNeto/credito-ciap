#!/usr/bin/env python3
"""Libera UMA publicacao quando o USUARIO pede explicitamente o push.

Le o prompt do usuario no stdin (JSON). Se (e somente se) o texto for um
pedido explicito de push, grava um token temporario que o `guarda.py` consome
na proxima vez que um `git push` for executado.

O token vive no TEMP (nao entra no git) e vale por TTL_PUSH segundos.
"""
import json
import os
import re
import sys
import tempfile
import time

TTL_PUSH = 600  # 10 minutos
ARQUIVO = os.path.join(tempfile.gettempdir(), "credito-ciap-push-autorizado")

# "pode fazer o push", "faz o push das alteracoes", "envia para o github"...
PEDIDO = re.compile(
    r"(pode|autoriza\w*|libera\w*|faz|fazer|fa[cç]a|fa[cç]er|envia\w*|publica\w*|sobe|subir)\b"
    r"[^.?!\n]{0,40}\b(push|publique\w*|github|reposit[oó]rio)\b",
    re.I,
)
# Pergunta ou metadiscussao NAO autorizam.
NAO_PEDIDO = re.compile(
    r"(preciso que|quero que|[eé]\s*poss[ií]vel|ser[áa]\s*poss[ií]vel|"
    r"como\s+far[ia]|como\s+fa[çc]o|como\s+faz|ser[aá]\s+que|qual\s+seria|"
    r"^\s*(como|por\s+que|porque|quando|onde|qual|quem))",
    re.I,
)


def main():
    try:
        e = json.load(sys.stdin)
    except Exception:
        return 0
    texto = (e.get("prompt") or "").strip()
    if not texto or len(texto) > 600:
        return 0
    if NAO_PEDIDO.search(texto):
        return 0
    if not PEDIDO.search(texto):
        return 0
    with open(ARQUIVO, "w", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.time(), "texto": texto[:200]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
