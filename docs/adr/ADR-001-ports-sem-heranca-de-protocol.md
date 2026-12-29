# ADR-001 — Ports sem herança de `typing.Protocol`

- **Status**: aceito
- **Data**: 2026-12-29
- **Escopo**: todos os microsserviços Python do Credito-CIAP

## Contexto

As *ports* (interfaces de saída) do `application/ports/` são declaradas como `typing.Protocol`:

```python
class RepositorioEmpresa(Protocol):
    async def obter_por_cnpj(self, cnpj: CNPJ) -> Empresa | None: ...
    ...
```

A implementação em `infrastructure/` herdava diretamente do protocol:

```python
class SqlAlchemyEmpresaRepository(RepositorioEmpresa):  # <- problematico
    ...
```

**Sintoma observado**: a construção da entidade de domínio a partir do modelo ORM
— `Empresa(id=..., cnpj=..., data_abertura=..., ...)` — levantava

```
TypeError: Empresa.__init__() got an unexpected keyword argument 'data_abertura'
```

apenas **dentro** de métodos da classe que herda do protocol. A mesma
construção, no nível do módulo, funcionava; e a chamada direta
`Empresa.__init__(obj, **kwargs)` também funcionava. O `__init__` da classe estava
correto (`inspect.signature` mostrava todos os campos) e `tp_init` não apontava
para ele.

## Causa

`typing.Protocol` (e `typing.Generic`) declaram `__slots__ = ()`. Ao herdar de uma
classe que possui `__slots__`, o CPython passa a resolver o `__init__` herdado
como ***slot wrapper***. O *slot wrapper* de `__init__` aceita apenas os nomes
declarados em `__slots__` como argumentos nomeados e recusa os demais com
`TypeError: <Classe>.__init__() got an unexpected keyword argument '<nome>'`.

Como `Protocol` é usada aqui apenas para **tipagem estrutural**, a herança não é
necessária: o Python é estructural e o `mypy` valida a compatibilidade de um
`Protocol` por *duck typing* (o implementador precisa apenas ter os métodos com
as assinaturas corretas).

## Decisão

**Implementações de port NÃO herdam de `typing.Protocol`.**

```python
# infrastructure/persistence/repositories/sqlalchemy_empresa_repository.py
class SqlAlchemyEmpresaRepository:          # sem heranca de Protocol
    """Satisfaz o port `RepositorioEmpresa` estruturalmente."""
```

O `Protocol` continua sendo usado:

- na **declaração** da port (`application/ports/`), como contrato de tipagem;
- nas **anotações** dos casos de uso e do container de DI.

O `mypy` continua garantindo a conformidade: passar
`SqlAlchemyEmpresaRepository` onde se espera `RepositorioEmpresa` só é aceito se
os métodos existirem com as assinaturas corretas.

## Consequências

### Positivas

- A construção de entidades de domínio volta a funcionar em qualquer contexto.
- Nenhuma dependência de `typing` em tempo de execução nas implementações.
- O contrato da port continua verificável em tempo de checagem estática.

### Negativas

- O `mypy` passa a exigir que a classe implementadora satisfaça o protocol
  estruturalmente (o que já era o caso) — sem perda de segurança de tipo.
- A herança explícita de `Protocol` (que sinalizava "isto implementa a port")
  deixa de aparecer na hierarquia de classes. A documentação da classe e o ADR
  cobrem essa lacuna.

### Metodologia

**Regra geral do projeto**: nenhuma classe de implementação em
`infrastructure/` herda de `Protocol`. Use herança apenas de classes de
negócio concretas. `Protocol` é contrato de tipagem, não de herança.
