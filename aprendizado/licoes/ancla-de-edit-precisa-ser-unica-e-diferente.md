---
slug: ancla-de-edit-precisa-ser-unica-e-diferente
vezes: 1
ultima: 2026-12-31
---

**O que aconteceu**: dois `edit` abortaram no `credit-service` sem tocar no
arquivo. O primeiro(devolvido "No changes to apply: oldString and newString
are identical") porque eu passei o mesmo texto nos dois campos - a chamada
nao mudaria nada. O segundo ("Found 2 matches for oldString, but expected
exactly one") porque o trecho procurado aparecia **duas vezes** no router:
eu tinha escrito a funcao `_saldo_vazio` duas vezes, e o `write` do arquivo
inteiro reproduziu a duplicata.

**Causa**: o `edit` exige que o `oldString` case **exatamente uma vez** e
que o `newString` seja **diferente** dele. "Found 2 matches" nao e um
problema de ancora: e o sintoma de codigo duplicado no arquivo, que so
aparece no diff - o erro em si nao diz onde esta a segunda copia. O
`oldString` igual ao `newString` e erro de chamada, nao de conteudo.

**Da próxima vez**: 1) antes do `edit`, confira que o `newString` muda
alguma coisa e que o trecho procurado e unico no arquivo; 2) se o erro
disser "Found 2 matches", procure a **duplicata** antes de tentar outra
ancora - ela pode ter vindo do proprio `write`; 3) ao escrever um arquivo
inteiro, revise se algum bloco foi colado duas vezes; 4) os dois erros
abortam **antes** de escrever, entao o arquivo fica intacto: da para
corrigir e tentar de novo sem medo.
