---
slug: mockar-cliente-que-o-construtor-cria
vezes: 1
ultima: 2026-12-31
---

**O que aconteceu**: os testes de `MinioStorageSped` (`sped-service`) ficaram 2
minutos rodando e falharam com `MaxRetryError` / `WinError 10061` (conexao
recusada em `localhost:9000`). O adapter **cria o `Minio(...)` dentro do
construtor** e guarda em `self._cliente`; o teste criava um `MagicMock` do
cliente mas **nao o injetava** - o `_op()` continuava chamando o cliente real.

Pior: o `monkeypatch.setattr("asyncio.to_thread", ...)` nao evitou a chamada de
rede, porque o problema nao era o `to_thread` e sim o cliente.

**Da proxima vez**:
1) leia o adapter **antes** de escrever o teste: se ele cria o cliente externo
no `__init__`, o mock precisa entrar ali (injecao no construtor) **ou**
substituir o atributo depois (`adapter._cliente = mock`);
2) o `asyncio.to_thread` **nao** evita I/O - ele apenas tira do event loop;
3) teste de adapter que fala com rede externa **precisa** de um cliente
substituido, senao o CI espera o timeout do socket (2min por teste, 4 testes
= 8min de suite).

**Alternativa preferida (proxima vez)**: deixar o construtor aceitar o
cliente como dependencia opcional, em vez de mexer em atributo privado do
adapter no teste.
