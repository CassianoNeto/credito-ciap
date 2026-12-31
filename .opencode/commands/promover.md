---
description: Lista licoes recorrentes (vezes >= 2) para promover a rule em .opencode/rules/, hook ou teste.
---

Você promove lições de `aprendizado/` a regra permanente **do Credito-CIAP**, com aprovação do usuário.

## O que fazer

1. Leia `aprendizado/INDICE.md` e os arquivos de `aprendizado/licoes/`.
2. Liste as lições com **`vezes >= 2`** (as recorrentes). Se o usuário apontar lições
   específicas, liste essas também.
3. Para cada lição, proponha **uma** destination:
   - **rule** em `.opencode/rules/` — regra de comportamento que vale para toda sessão
     (ex.: encoding, contrato com o app, quando delegar);
   - **hook** em `.opencode/hooks/` — o que precisa ser **impedido** de forma mecânica
     (ex.: bloquear comando perigoso, bloquear gravação em ANSI);
   - **teste** — o que precisa ser **provado** (ex.: travar com teste de caracterização).
4. Mostre o **conteúdo exato** do arquivo que você proposes criar (caminho + texto).
5. Aponte também lições **velhas ou duplicadas** para apagar (e o que apagar).

## Regras

- **NÃO grava nada sem o usuário responder que aprova.** Você propõe; o usuário
  aprova; só depois você cria o arquivo.
- Não mexa em `aprendizado/diario/` e não edite código do produto sem o usuário pedir.
- Uma lição vira **uma** regra, não três: escolha a destination mais forte e diga por quê.
- Ao propor, aponte o arquivo exato onde a regra mora hoje (`.opencode/rules/telas.md`,
  `.opencode/rules/encoding.md`) quando a lição se encaixar em uma delas.
