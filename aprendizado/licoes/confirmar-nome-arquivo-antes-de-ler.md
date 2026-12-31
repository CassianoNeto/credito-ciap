---
slug: confirmar-nome-arquivo-antes-de-ler
vezes: 1
ultima: 2026-12-30
---

**O que aconteceu**: a leitura de
`services/ingestion-service/infrastructure/persistence/repositories/arquivo_repository.py`
falhou com "File not found". O proprio erro devolviu a sugestao
`sqlalchemy_arquivo_repository.py`, que e o nome real do arquivo.

**Causa**: o nome do arquivo foi inferido em vez de copiado do padrao real do
repositorio. No Credito-CIAP, todo repositorio SQLAlchemy mora em
`infrastructure/persistence/repositories/` e leva o prefixo `sqlalchemy_`
(`sqlalchemy_empresa_repository.py`, `sqlalchemy_arquivo_repository.py`,
`sqlalchemy_lote_repository.py`).

**Da próxima vez**: 1) rode `glob` em
`services/*/infrastructure/persistence/repositories/*.py` para confirmar o nome
exato antes de ler; 2) ao criar um repositorio novo, nomeie-o
`sqlalchemy_<dominio>_repository.py`; 3) se o `read` falhar, use a sugestao
"Do you mean one of these?" que o proprio erro devolve.
