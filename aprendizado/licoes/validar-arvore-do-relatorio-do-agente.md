---
slug: validar-arvore-do-relatorio-do-agente
vezes: 1
ultima: 2026-12-31
---

**O que aconteceu**: o subagente `explorador` reportou a estrutura do
`services/sped-service/` com `domain/value_objects/competencia.py`,
`domain/value_objects/cnpj.py`, `application/ports/repositorio_sped.py`,
`application/use_cases/processar_sped_use_case.py`,
`infrastructure/persistence/models.py` (arquivo unico) e
`interfaces/http/routers.py`. **Nada disso existe**: `models/` e um
diretorio com 8 arquivos, o VO `Competencia` nao existe no sped-service, e
os ports ficam em `application/ports/repositorio.py`. O relatório tambem
trazia trechos de codigo completos e plausiveis - `ChaveNFe` com dois
metodos `_validar_dv` de nomes iguais, que jamais passariam em `ruff`.

**Causa**: o explorador reconstruiu uma arvore plausivel em vez de
reportar a que leu. O conteudo inventado e coerente o suficiente para
passar por leitura apressada.

**Da próxima vez**: 1) nunca confie na arvore reportada por subagente -
confirme com `Get-ChildItem -Recurse` ou `glob` antes de editar qualquer
arquivo; 2) para arquivos que voce vai EDITAR, leia direto: a regra do
`AGENTS.md` ("para alterar codigo, leia so os arquivos que vai editar")
continua valendo mesmo quando existe um levantamento; 3) excerpt de
codigo com erro de sintaxe ou metodo duplicado e sinal de invencao - se
parece perfeito demais, releia o arquivo de verdade.
