# 06 — Código Limpo (Clean Code)

Referência: Robert C. Martin, *Clean Code* (2008).

## Nomenclatura

- **Português ou inglês, mas consistente.** Este projeto usa **inglês para identificadores de código** e
  **português para mensagens de log, de erro de negócio e textos de UI**. Nunca misture no mesmo nível: se o nome é
  `credit_service`, a mensagem é "Crédito não encontrado".
- Funções: `verbo substantivo` — `calcular_credito`, `criar_empresa`. Booleanos com prefixo `is_/has_/should_/can_`.
- Coleções: plural (`empresas`, `notas`). Objeto único: singular (`empresa`, `nota`).
- Constantes: `UPPER_SNAKE_CASE` no módulo de constantes compartilhadas, nunca duplicada.
- Evite abreviações: `emp` → `empresa`, `cred` → `credito`, `qtd` → `quantidade`. Exceções consagradas: `id`, `db`, `io`.

## Funções

- **Uma função faz uma coisa.** Se o nome precisa de "e" ("validar e salvar"), são duas funções.
- **Pequenas.** Se ultrapassa ~30 linhas, extraia.
- **Early return.** Guard clauses invertidas: `if not cond: return` em vez de `if cond: ... else: ...` aninhado.
- Máximo 3 níveis de indentação. Acima disso, extraia.
- **Sem efeito surpresa.** Um nome que diz `get`/`find` não escreve. `find` pode devolver `None`; `get` levanta erro.
- Parâmetros: até 3. Acima disso, use um DTO/objeto de parâmetro.
- Use *early exit* e *guard clauses* sobre `else` aninhado.

```python
# Ruim
def processar(arquivo, empresa, flag):
    if arquivo:
        if empresa:
            if flag:
                return parse(arquivo, empresa)
            else:
                return None
        else:
            raise ValueError()

# Bom
def processar(arquivo: Arquivo, empresa: Empresa, *, forcar: bool) -> Resultado | None:
    if not empresa.ativa:
        raise EmpresaInativa(empresa.cnpj)
    if not forcar and arquivo.ja_processado:
        return None
    return parse(arquivo, empresa)
```

## Comentários

> "O código deve falar por si. Use comentários apenas para explicar o **porquê**, nunca o **o quê**."

- Comentário explica decisão de negócio, workaround de framework, ou restrição legal.
- Não comente código óbvio. Não comente código morto — **remova**.
- TODO deve ter responsável e ticket: `# TODO(CIAP-412): ...`. Sem ticket, não comente; faça.
- Docstring em toda entidade, value object, caso de uso e port: o quê, para quê, e contrato/pré-condições.

## Formatação

- **Line length: 100 caracteres** (ruff `line-length = 100`).
- Formatador: **ruff format** (equivalente ao Black, mais rápido). Imports: **ruff check --fix** com isort.
- Type hints **obrigatórios** em funções públicas, entidades e use cases. `Any` é proibido na fronteira do domínio.
- `from __future__ import annotations` em módulos com type hints circulares.

## Nomes de arquivos

- `snake_case.py` para módulos Python. `kebab-case` para arquivos Angular.
- Um arquivo = um conceito. `empresa.py` não contém `empresa_repository.py` junto.
- `__init__.py` vazio (sem re-exports "de conveniência") — imports explícitos tornam a dependência visível.

## Erros e tratamento

- **Não engula exceções.** `except Exception: pass` é proibido. Se não sabe o que fazer, deixe subir.
- `except` deve capturar **exceções específicas**. Capture e registre (`logger.exception`) e, se for erro de domínio, traduza.
- Erros de negócio: exceção de domínio com dados estruturados.
- Erros de sistema: `logger.error("...", extra={...})` e exceção de infraestrutura.
- **Nunca** exponha traceback ou mensagem interna de banco na resposta HTTP. O handler global registra o detalhe e devolve
  código + mensagem genérica.

```python
# Ruim
try:
    resultado = repo.salvar(empresa)
except Exception:
    pass

# Bom
try:
    await repo.salvar(empresa)
except IntegrityError as exc:
    logger.exception("falha ao salvar empresa", extra={"cnpj": str(empresa.cnpj)})
    raise EmpresaJaCadastrada(empresa.cnpj) from exc
```

## Estrutura de dados

- Prefira `dataclass(frozen=True)` a dicionários para dados estruturados.
- Prefira `Enum` a strings mágicas. `RegimeTributario.REAL` > `"real"`.
- Prefira `Decimal` a `float` para dinheiro (ver `02-dominio-ciap-sped.md`).
- Use `NamedTuple`/`dataclass` para tuplas com significado; use tupla crua só para posições óbvias (x, y).
- Evite dicionários com chaves mágicas — use `TypedDict` ou dataclass.

## Concorrência

- `async`/`await` em todo o caminho I/O. Nenhum `time.sleep`, `requests`, `psycopg2` síncrono em código async.
- `asyncio.gather` para paralelismo; `TaskGroup` (Python 3.11+) para grupos com cancelamento automático.
- Timeout e retry **sempre** em chamadas de rede (HTTP a outro serviço, Redis, storage).
- Nenhum estado global mutável entre requisições.

## Testes (resumo; detalhes em `09-testes-qualidade.md`)

- Um teste, uma asserção conceitual. Nome do teste descreve o comportamento:
  `test_deve_rejeitar_cnpj_invalido_na_cadastrar_empresa`.
- AAA: Arrange, Act, Assert, com linha em branco separando.
- Arrange longo → extraia *builder* (`tests/factories/`).
- Não teste implementação, teste comportamento observável.
- Teste de domínio **não** toca banco nem rede — use fakes em memória das ports.

## Código gerado

- Arquivos gerados (ex.: OpenAPI client Angular, migrations geradas) ficam em pastas claras (`generated/`), com cabeçalho
  `"AUTO-GENERADO. NÃO EDITE."` e **excluídos do lint**.
- Migrations Alembic são geradas, mas **revisadas manualmente** antes de aplicar.

## Git

- Commits no formato Conventional Commits: `feat(credit-service): apura saldo por competência`.
- Escopo no commit = nome do serviço.
- Um commit = uma mudança coerente. Não misture refactor e feature.
- Branch: `feat/<ticket>-<slug>`, `fix/<ticket>-<slug>`.
- **Nunca** commit de segredos, `.env`, dumps de banco ou arquivos de cliente (SPED/XML) — ver `.gitignore`.
