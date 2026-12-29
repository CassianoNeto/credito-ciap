# 05 — Arquitetura Limpa (Clean Architecture)

Referência: Robert C. Martin, *Clean Architecture* (2017). Adaptação para Python/FastAPI.

## Regra de dependência (a mais importante)

**As dependências apontam para dentro. Dependências nunca apontam para fora.**

```
            ┌─────────────────────────────────────────┐
            │  shared/contracts  (frameworks livres)   │  ← camada mais externa do domínio
            └───────────────────┬─────────────────────┘
                                │
            ┌───────────────────▼─────────────────────┐
            │  DOMÍNIO                                │  ← não conhece nada externo
            │  entities, value_objects, services       │
            │  exceptions                              │
            └───────────────────┬─────────────────────┘
                                │
            ┌───────────────────▼─────────────────────┐
            │  APLICAÇÃO                              │
            │  use_cases, ports (interfaces), dto       │
            └───────────────────┬─────────────────────┘
                                │  (implementa as ports)
            ┌───────────────────▼─────────────────────┐
            │  INFRAESTRUTURA / INTERFACES            │
            │  persistence, adapters, message_bus       │
            │  http (routers), workers (consumers)     │
            └─────────────────────────────────────────┘
```

- `domain/` **não importa** FastAPI, SQLAlchemy, Polars, Redis, boto3, `datetime.now()`.
- `application/` **não importa** SQLAlchemy nem FastAPI. Só `domain` e `ports`.
- `infrastructure/` e `interfaces/` importam `application`, `domain` e `shared/contracts`.

> `Pydantic` é exceção pragmática: **contratos** e **DTOs de entrada/saída** usam Pydantic, mas **entidades de
> domínio** usam `dataclass` pura com validação própria. Isso mantém o domínio testável sem dependências.

## Componentes e responsabilidades

### Entidade (`domain/entities/`)
- `dataclass` com invariantes garantidos no `__post_init__`.
- Métodos de negócio que expressam a regra (mutam ou devolvem novo estado).
- Sem dependência de ORM. Sem `session`/`db`.
- Não sabe como ser salva.

```python
@dataclass(frozen=True, slots=True)
class ChaveNFe:
    """Chave de acesso da NF-e (44 dígitos) com validação de DV módulo 11."""

    valor: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"\d{44}", self.valor):
            raise ChaveNFeInvalida(self.valor)
        if not self._validar_dv(self.valor):
            raise ChaveNFeInvalida(self.valor)

    @property
    def cnpj_emissor(self) -> str:
        return self.valor[6:20]
```

### Value Object (`domain/value_objects/`)
- Imutável, sem identidade, comparado por valor.
- Faz validação e conversão de formato na construção.
- `Money` usa `Decimal`, currency BRL. Nunca `float`.

### Domain Service (`domain/services/`)
- Lógica que não pertence a uma única entidade (ex.: `CalcularParcelaCiap`, `DetectorImobilizadoOmitido`).
- **Sem estado**. Recebe entradas, devolve saídas.

### Port (`application/ports/`)
Interface de saída para dependência externa. Use `typing.Protocol` (duck typing, sem herança) ou `abc.ABC`.

> ⚠️ **Regra do projeto (ADR-001): implementações de port em `infrastructure/` NÃO herdam de `typing.Protocol`.**
> `Protocol` declara `__slots__ = ()`; herdar dele faz o CPython resolver o `__init__` herdado como *slot wrapper*,
> que recusa argumentos nomeados fora de `__slots__` com
> `TypeError: <Classe>.__init__() got an unexpected keyword argument '<nome>'` — quebrando a construção das
> entidades de domínio dentro dos métodos da implementação. A conformidade é garantida pelo `mypy` (tipagem
> estrutural), não pela herança.

```python
class RepositorioEmpresa(Protocol):
    async def obter_por_cnpj(self, cnpj: CNPJ) -> Empresa | None: ...
    async def salvar(self, empresa: Empresa) -> None: ...
```

```python
# infrastructure/ — implementa a port SEM herdar de Protocol
class SqlAlchemyEmpresaRepository:
    """Satisfaz o port `RepositorioEmpresa` estruturalmente."""
```

### Use Case (`application/use_cases/`)
- **Um caso de uso por classe**, nomeado em verbo no infinitivo: `CadastrarEmpresa`, `CalcularParcelaCiapUseCase`.
- `execute()` recebe **um** DTO de entrada e retorna **um** DTO de saída (ou `None`).
- Orquestra: valida entrada → carrega agregado via port → aplica regra → persiste → retorna.
- **Não** contém `if/else` de regra de negócio complexa — isso vai para o domínio.
- **Não** conhece FastAPI nem ORM.

```python
class CadastrarEmpresaUseCase:
    def __init__(self, repo: RepositorioEmpresa, relogio: Relogio, ids: GeradorId) -> None: ...

    async def execute(self, comando: CadastrarEmpresaComando) -> EmpresaResponse:
        ...
```

### Repository (`infrastructure/persistence/repositories/`)
- Implementa a `port` do domínio. **Fica na infraestrutura**, não no domínio.
- Traduz entre entidade de domínio e modelo ORM. Contém as queries.
- Nunca devolve modelo ORM à aplicação — converte para entidade.

### Router (`interfaces/http/routers/`)
- Traduz HTTP ↔ caso de uso. **Sem regra de negócio.** Sem `if` de domínio.
- Traduz `DomainError` → status HTTP (handler global de exceção).
- Valida *formato* de entrada (Pydantic); valida *regra* no domínio.

## Container de DI

Composição na borda: `core/container.py`. Só a borda conhece implementações concretas.

```python
# core/container.py
container = Container(
    repositorio_empresa=SQLAlchemyCompanyRepository(session_factory),
    relogio=RelogioSistema(),
)
```

- Casos de uso recebem dependências **via construtor** (injeção por construtor). Nunca `global` nem service locator
  espalhado.
- FastAPI resolve dependências via `Depends`, chamando o container.

## Exceções

- `domain/exceptions/`: erros de regra de negócio (`EmpresaNaoEncontrada`, `CNPJInvalido`, `TransicaoDeStatusInvalida`).
- `core/errors.py`: mapeamento global `DomainError → HTTPResponse` com `code` estável no payload.
- Nunca levantar `HTTPException` dentro de `domain/` ou `application/`.
- Nunca vazar `IntegrityError` de banco para a API — traduza para erro de domínio no repository.

## Contrato de código com a camada web

```python
# interfaces/http/routers/empresas.py
@router.post("", response_model=EmpresaResponse, status_code=201)
async def cadastrar(
    request: CadastrarEmpresaRequest,
    caso_de_uso: Annotated[CadastrarEmpresaUseCase, Depends(get_cadastrar_empresa)],
) -> EmpresaResponse:
    return await caso_de_uso.execute(request.to_dominio())
```

## Anti-padrões proibidos

| Anti-padrão | Por quê | Correto |
|---|---|---|
| `service.py` gigante com 800 linhas | Não é Clean Architecture | Um caso de uso por arquivo |
| Entidade com coluna `session`/`db` | Domínio acoplado ao banco | Repository mapeia |
| `if status == "X"` no router | Regra na camada web | Domain service |
| `from services.other import X` | Rompe isolamento | Contrato em `shared/contracts` + client HTTP |
| `utils.py` com 40 funções soltas | Saco de gatos | Módulo por tema |
| `datetime.now()` no domínio | Teste não determinístico | Port `Relogio` |
| `print()` no lugar de logger | Sem contexto/tracing | `logging` estruturado |
| `except Exception: pass` | Falha silenciosa | `except Especifico` + `logger.exception` |
| `class Impl(MeuProtocol)` | `Protocol` tem `__slots__` → *slot wrapper* quebra o `__init__` | Implementa a port sem herdar (ADR-001) |
