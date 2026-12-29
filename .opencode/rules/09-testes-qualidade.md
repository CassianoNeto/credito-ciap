# 09 — Testes e Qualidade

## Pirâmide

```
        /\          E2E (Playwright)          ~5%   — fluxos críticos do dashboard
       /  \         Integração (API+DB real)  ~25%  — repositories, routers, SSE
      /    \        Unitário (domínio)         ~70%  — regras de negócio, sem I/O
     /______\
```

## Cobertura mínima

| Alvo | Mínimo |
|---|---|
| `domain/` (backend) | **90%** |
| `application/` (backend) | **80%** |
| `infrastructure/` | 60% |
| Front (componentes com lógica) | 70% |
| Regras fiscais críticas (CIAP 1/48, cruzamento, divergência) | **100% dos cenários de borda** |

## Ferramentas

- **pytest** + `pytest-asyncio` (modo `auto`) + `pytest-cov`.
- **hypothesis** para testes de propriedade em value objects (CNPJ, ChaveNFe, Competencia) e na regra 1/48.
- **mypy** em modo estrito sobre `domain/` e `application/`.
- **ruff** para lint e formatação.
- **ESLint + Prettier** no front; **Playwright** para E2E.
- **Factory Boy** ou **builders** próprios em `tests/factories/` para dados de entrada.

## Regras

- Nomes no formato `test_deve_<comportamento>_<resultado>`:
  `test_deve_estornar_proporcionalmente_ao_indice_de_participacao`.
- **AAA** com linha em branco separando Arrange / Act / Assert.
- Arrange longo → **builder** (`tests/factories/empresa_factory.py`).
- Teste de domínio **não** toca banco nem rede: use **fakes** em memória das ports (em `tests/doubles/`).
- Teste de integração usa **banco real** em container (SQLite file temporário), não mock.
- Um teste, uma asserção conceitual. Se precisa de 5 asserts, são 5 testes.
- **Teste de regressão obrigatório** para todo bug corrigido (ver skill `corretor`).

## Fixtures

```python
# tests/conftest.py
@pytest.fixture
def session(tmp_path) -> Iterator[Session]:
    """Sessão SQLite em arquivo temporário com WAL e FKs habilitadas."""
    engine = create_engine(f"sqlite:///{tmp_path / 'test.sqlite'}")
    with Session(engine) as session:
        yield session
```

- Fixture de **empresa** com CNPJ válido sintético (`12.345.678/0001-99`), regime, UF, contador.
- Fixture de **SPED sintético** mínimo (bloco `0000` + `G110` + `G125` + `G130`/`G140` + `C100`/`C170`) — o parser
  deve ser testado com arquivos factories, não com arquivos reais do cliente.

## Testes que não podem faltar (regra fiscal)

| # | Cenário | Onde |
|---|---|---|
| 1 | Parcela 1..48 correta, com ajuste de resíduo na última | `test_calculo_parcela_ciap` |
| 2 | Parcela 49 → erro | `test_calculo_parcela_ciap` |
| 3 | Estorno proporcional com índice de participação 0,5 | `test_estorno_proporcional` |
| 4 | Baixa no mês 10 estorna 38/48 | `test_estorno_baixa_anticipada` |
| 5 | Índice 0 (isento) → estorno total | `test_estorno_total_isento` |
| 6 | Competência sem saldo → estorno 0, sem erro | `test_estorno_sem_saldo` |
| 7 | Somatório das 48 parcelas == base (tolerância 0,01) | `test_soma_parcelas` |
| 8 | CNPJ/CNPJ inválido rejeitado | `test_value_objects` |
| 9 | Chave NFe com DV errado rejeitada | `test_value_objects` |
| 10 | XML com CFOP 1551 + NCM 8471 + valor ≥ limite, ausente no Bloco G → divergência | `test_cruzamento` |
| 11 | Mesmo XML presente em `G130` → **sem** divergência | `test_cruzamento` |
| 12 | XML de remessa (CFOP 1451) → não gera divergência | `test_cruzamento` |
| 13 | XML abaixo do limite de capitalização → não gera divergência | `test_cruzamento` |
| 14 | Parser rejeita registro/código desconhecido | `test_parser_sped` |
| 15 | Reprocessamento é idempotente (mesmo sha256 → mesmo resultado) | `test_ingestao` |
| 16 | Falha em 1 CNPJ não interrompe os demais | `test_worker_isolamento` |
| 17 | Lock por CNPJ serializa 2 jobs do mesmo CNPJ | `test_lock_cnpj` |
| 18 | Escopo de CNPJ aplicado no SQL | `test_escopo_cnpj` |
| 19 | Endpoint sem permissão → 403 | `test_rbac` |
| 20 | Regime presumido sinaliza limite de apropriação | `test_limite_presumido` |

## CI

`.github/workflows/ci.yml` (ou equivalente):

```
1. lint        -> ruff check + ruff format --check + mypy + eslint
2. test        -> pytest -q --cov  (services + shared/contracts)
3. build       -> docker build dos serviços + ng build do front
4. e2e         -> docker compose up + playwright test
```

- **Falha em qualquer etapa bloqueia o merge.**
- Coverage report publicado como artefato.
- Build das imagens: cache de camadas por `requirements`/`package-lock`.

## Definition of Done (DoD)

- [ ] Regras de negócio em `domain/` com teste unitário.
- [ ] Caso de uso em `application/` com teste (fake das ports).
- [ ] Endpoint com schema Pydantic documentado (OpenAPI gerado).
- [ ] Migration criada (se houver mudança de schema) e revisada.
- [ ] Contrato em `shared/contracts/` atualizado se a API mudou.
- [ ] Logs estruturados com `trace_id` nas ações relevantes.
- [ ] Teste de regressão escrito (se era bug).
- [ ] `ruff`, `mypy`, `pytest`, `eslint` passando.
- [ ] Nenhum `TODO` sem ticket.
