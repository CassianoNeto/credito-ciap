# Lições aprendidas (uma linha por lição, no máximo 30)

1. Antes de ler ou criar um repositório, rode `glob` em `services/*/infrastructure/persistence/repositories/*.py` e adote o prefixo `sqlalchemy_` no nome.
2. Não reaproveite um `oldString` de `edit` após um `write`/`edit`/formatação no mesmo arquivo: releia o trecho antes de editar.
3. CNPJ de teste vem de factory com DV calculado (`tests/factories/cnpj_factory.py`), nunca de literal — endpoint que valida CNPJ expõe o número mágico antigo.
4. Adapter que cria o cliente externo no `__init__` exige mock injetado no atributo depois da construção: `asyncio.to_thread` não evita I/O de rede.
5. Árvore reportada por subagente pode ser inventada: confirme com `Get-ChildItem`/`glob` antes de editar qualquer arquivo.
6. `Money` do contrato compartilhado serializa como envelope `{"valor": "..."}`: extraia com `Decimal(dado["valor"])`, nunca `Decimal(resposta["campo"])`.
7. Âncora de `edit` precisa ser única e diferente do novo texto: "Found 2 matches" é código duplicado no arquivo, não âncora ambígua.
