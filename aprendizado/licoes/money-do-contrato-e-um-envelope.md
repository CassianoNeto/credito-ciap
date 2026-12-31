---
slug: money-do-contrato-e-um-envelope
vezes: 1
ultima: 2026-12-31
---

**O que aconteceu**: o contrato compartilhado `Money`
(`shared/contracts/contracts/common/tipos.py`) e um `BaseModel` com o
campo `valor: Decimal`. Ao serializar em JSON, ele vira
`{"valor": "58.32"}` - **nao** `58.32`. O teste de integracao do
`credit-service` quebrava com
`TypeError: conversion from dict to Decimal is not supported` ao fazer
`Decimal(resposta.json()["saldo"]["saldo_final"])`.

**Causa**: o nome `Money` sugere um numero, e o `Decimal` dentro dele
faz o leitor supor serializacao plana. Alem disso, o Pydantic v2 serializa
`Decimal` como string (para nao perder precisao), entao o valor chega
como texto.

**Da próxima vez**: 1) ao consumir um contrato compartilhado em teste,
leia o `model_dump()` do modelo antes de assumir o formato do JSON; 2)
para `Money`/`Percentual`, extraia sempre o envelope: `Decimal(dado["valor"])`;
3) se um teste HTTP quebrar com `TypeError` em `Decimal(...)`, o problema
e o envelope do contrato, nao o valor.
