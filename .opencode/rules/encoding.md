---
paths: ["services/**/*.py", "shared/**/*.py", "frontend/src/**/*.ts", "frontend/src/**/*.html", "docs/**/*.md"]
---

# Codificação de arquivos (encoding)

Vale para todo arquivo de texto do repositório. O motivo de existir: **reescrever um arquivo numa codificação
diferente corrompe o conteúdo** e a diff fica ilegível — e o repositório guarda acentos em português.

## 1. Estado real verificado (2026-12-30)

Verificado nos 547 arquivos de texto do repositório (`.py`, `.ts`, `.html`, `.scss`, `.md`, `.json`, `.yml`, `.toml`,
`.ps1`, `.sql`, `.txt`):

| Fato | Resultado |
|---|---|
| Arquivos em Windows-1252 (ou outra codificação não-UTF-8) | **0** |
| Arquivos com BOM | **0** |
| Arquivos sem newline final | **0** |
| Quebra de linha | **mista**: 30 arquivos CRLF, 191 LF-only |
| Arquivos `.pas` / `.dpr` / `.dfm` (Delphi) | **0** — não existe Pascal neste repositório |

Os **únicos** bytes não-UTF-8 do repositório são binários: `services/companies-service/data/diag.sqlite`,
`diag.sqlite-shm`, `diag.sqlite-wal`, `diag5.sqlite`, `diag5.sqlite-shm` (artefatos locais de banco).

**Consequência prática:** o risco aqui não é "o arquivo está em cp1252 e eu vou regravar em UTF-8". O risco real é
**regravar em UTF-8 quem já está em UTF-8** e, no caminho, mudar BOM, mudar CRLF→LF ou introduzir acento escapado.
Não há arquivo em codificação exótica para ser preservado — a regra abaixo é para **não estragar** o que existe.

## 2. Como descobrir a codificação de um arquivo ANTES de editar

Rode o detector **antes** de abrir o arquivo no editor, e de novo **depois** de editar, para comparar.

```powershell
python -c "import sys,pathlib; b=pathlib.Path(sys.argv[1]).read_bytes(); print('BOM-utf8' if b[:3]==b'\xef\xbb\xbf' else 'sem BOM', end=' '); b.decode('utf-8'); print('utf-8 ok')" <arquivo>
```

- Imprime `utf-8 ok` → o arquivo é UTF-8 puro (sem BOM). **Edite assim mesmo.**
- Levanta `UnicodeDecodeError` → o arquivo **não** é UTF-8. Só então descubra qual é, com:

```powershell
python -c "import sys,pathlib; b=pathlib.Path(sys.argv[1]).read_bytes(); print(b.decode('cp1252', errors='replace')[:300])" <arquivo>
```

Se o resultado for lixo (`�` no lugar de acentos), o arquivo é binário — **não edite**.

Auditoria do repositório inteiro — imprime **só** os arquivos que **não** decodificam em UTF-8 estrito (o comando
que produziu a tabela da seção 1):

```powershell
$enc = New-Object System.Text.UTF8Encoding($false, $true)
Get-ChildItem -Recurse -File -Include *.py,*.ts,*.md,*.json,*.html,*.scss |
  Where-Object { $_.FullName -notmatch 'node_modules|dist|\.angular|\.git\\' } |
  ForEach-Object { try { [void]$enc.GetString([System.IO.File]::ReadAllBytes($_.FullName)) } catch { $_.FullName } }
```

Saída vazia = tudo em UTF-8. Saída não vazia = investigue antes de editar qualquer coisa.

## 3. Regras ao editar

1. **Nunca regrave um arquivo em outra codificação.** Todo arquivo de texto do repositório é UTF-8; se o detector
   apontar algo diferente, é porque o arquivo é binário ou veio de fora — **pare e pergunte**, não converta.
2. **Nunca introduza BOM** em arquivo que não tem.
3. **Não converta CRLF↔LF** sem necessidade. O repositório é misto; cada arquivo tem que continuar como está.
   O projeto **não tem `.gitattributes`**, então o Git não normaliza nada por você: respeite o que cada arquivo já usa.
4. **Acentos saem literais, nunca escapados** (`ç`, `ã`, `é` — não `ç`, não `\u00e7`). Python 3 e TypeScript leem
   UTF-8 por padrão; não é preciso `# -*- coding: utf-8 -*-`.
5. **Não edite binário.** `*.sqlite`, `*.sqlite3`, `*.db` e tudo em `**/data/**` já são bloqueados por
   `.opencode/opencode.jsonc` (permissões) e por `.opencode/plugins/ciap-arquitetura-guard/index.ts` (guarda de dados).
6. **Cuidado com o console do Windows.** `Get-Content` sem `-Encoding` em PowerShell 5.1 assume a codificação do
   sistema (cp1252 em PT-BR) e devolve lixo ou `?` no lugar de acentos. **Use `Get-Content -Encoding UTF8`** ou, melhor,
   leia com `Read`/Grep do harness, que decodifica UTF-8 corretamente.
7. **Antes de salvar, confira o diff.** `git diff` mostra `Ã§`, `â‚¬` ou `?` se houve reencode — sinal de que o arquivo
   foi regravado na codificação errada. Corrija e regrave em UTF-8 antes de commitar.
