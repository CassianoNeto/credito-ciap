---
slug: reler-arquivo-antes-de-encadear-edit
vezes: 2
ultima: 2026-12-31
---

**O que aconteceu**: o `edit` em
`services/sped-service/tests/unit/application/fakes.py` falhou com "Could not
find oldString. It must match exactly, including whitespace and indentation".
O `oldString` usado era de uma versao anterior do arquivo, reescrita por um
`write` anterior na mesma sessao. O erro devolveu as linhas mais proximas
("The closest lines in the file are: 100: saldos = self").

Aconteceu de novo (2a vez) em
`services/credit-service/interfaces/http/dependencies.py`: o `ruff check
--fix` tinha reordenado os imports entre a leitura e o `edit`, e a ancora
nao existia mais.

**Causa**: o `oldString` foi montado a partir de uma leitura antiga e nao foi
invalidado pela reescrita do arquivo. O `edit` casa o texto **exatamente**,
inclusive espacos, indentacao e quebras de linha. **Qualquer** tool que
reescreva o arquivo invalida a ancora - inclusive um formatador automatico
(`ruff format`, `ruff check --fix`), que e o caso mais facil de esquecer
porque nao parece uma edicao.

**Da próxima vez**: 1) releia o trecho imediatamente antes de cada `edit`,
sobretudo se houve um `write`/`edit` no mesmo arquivo desde a ultima leitura;
2) ao receber "Could not find oldString", use as linhas devolvidas no erro
para reancorar o `oldString` em vez de reescrever o arquivo inteiro;
3) nunca reaproveite um `oldString` capturado antes de uma reescrita;
4) se rodou formatador/lint automatico no arquivo desde a leitura, releia
obrigatoriamente.
