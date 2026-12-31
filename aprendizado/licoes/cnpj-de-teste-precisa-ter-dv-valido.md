---
slug: cnpj-de-teste-precisa-ter-dv-valido
vezes: 1
ultima: 2026-12-31
---

**O que aconteceu**: os 10 testes de integracao HTTP do `sped-service` falharam
com `422 CNPJ_INVALIDO` logo apos a Fase 4 criar o endpoint
`POST /api/v1/sped/arquivos/{arquivo_id}/processar`. O CNPJ usado no fixture era
`"12345678000199"` - **numero magico herdado dos testes unitarios**, cujo digito
verificador nao fecha.

**Causa**: os testes unitarios do caso de uso passavam o CNPJ como string crua
(o VO `CNPJ` so e validado no endpoint HTTP), entao o numero invalido passou
despercebido. Quando a camada de interfaces passou a validar o CNPJ com o VO
(`domain/value_objects/chave_nfe.py`), o fixture quebrou.

**Da proxima vez**:
1) CNPJ de teste **sempre** vem de uma factory que calcula o DV
(`tests/factories/cnpj_factory.py`), nunca de um literal;
2) ao criar um endpoint que valida CNPJ, revise os fixtures antigos: eles podem
carregar CNPJs invalidos que so apareciao na mensagem de erro;
3) `domain/value_objects/chave_nfe.py` tem `CNPJ` e `ChaveNFe` com DV proprio -
usar a factory e a forma barata de nao repetir o bug.
