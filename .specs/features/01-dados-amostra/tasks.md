# 01 — Dados e amostra — Tasks

## Execution Protocol (MANDATORY -- do not skip)

Implement these tasks with the `tlc-spec-driven` skill: **activate it by name and follow its Execute flow and Critical Rules.** Do not search for skill files by filesystem path. The skill is the source of truth for the full flow (per-task cycle, sub-agent delegation, adequacy review, Verifier, discrimination sensor).

**If the skill cannot be activated, STOP and tell the user — do not proceed without it.**

---

**Design**: `.specs/features/01-dados-amostra/design.md`
**Status**: Draft

---

## Test Coverage Matrix

> Generated from project guidelines and spec — confirm before Execute. Guidelines found: PRD RNF03, RNF04 ("teste automatizado no pytest", "CI com lint e testes a cada push") and AD-001. The repo has no tests yet, so the strong defaults apply.

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
| ---------- | ------------------ | -------------------- | ---------------- | ----------- |
| Lógica pura (`config`, `amostra`) | unit | Todos os ramos; 1:1 com os ACs; todo edge case listado | `tests/unit/test_*.py` | `uv run pytest -m "not integration" -q` |
| Download (`download`) | unit (HTTP falso em `localhost`, `http.server` numa thread, porta 0) | Seleção, pulo por tamanho, 3 tentativas, falha da API, manifest | `tests/unit/test_download.py` | `uv run pytest -m "not integration" -q` |
| SQL e acesso a dados (`db`, `carga`, `qualidade`, `sql/*.sql`) | integration (PostgreSQL + ZIPs sintéticos gerados por `tests/fixtures/sintetico.py`) | Todos os ACs de Carga, Amostra (paridade), Cadastro e Checagens, mais edge cases e caminhos de erro | `tests/integration/test_*.py` | `uv run pytest -m integration -q` |
| CLI (`__main__`) | unit (ajuda, comandos ainda não implementados) + integration (`baixar` com HTTP falso, `carregar` nos fixtures) | Sucesso e cada código de saída ≠ 0 | `tests/unit/test_cli.py`, `tests/integration/test_cli.py` | as duas acima |
| Política de arquivos versionados | unit | INF-04 | `tests/unit/test_politica_arquivos.py` | `uv run pytest -m "not integration" -q` |
| Infra (`pyproject.toml`, `Makefile`, CI, `.env.example`) | none | — (build gate) | — | build gate |

## Parallelism Assessment

> Generated from codebase — confirm before Execute.

| Test Type | Parallel-Safe? | Isolation Model | Evidence |
| --------- | -------------- | --------------- | -------- |
| unit | Yes | Funções puras, `tmp_path` e servidor HTTP falso por teste na porta 0 | Padrão definido na T6 |
| integration | No | Um PostgreSQL compartilhado; schema temporário por sessão e `TRUNCATE` entre testes | `tests/integration/conftest.py` (T7) |

## Gate Check Commands

> Generated from codebase — confirm before Execute.

| Gate Level | When to Use | Command |
| ---------- | ----------- | ------- |
| Quick | Depois de tasks só com testes unitários | `uv run pytest -m "not integration" -q` |
| Full | Depois de tasks com testes de integração (exige `DATABASE_URL`) | `uv run pytest -q` |
| Build | Fim de fase ou task de infraestrutura | `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` |

---

## Execution Plan

### Phase 1: Scaffold (Sequential)

```
T1 → T2 → T3
```

### Phase 2: Lógica pura (Parallel OK)

```
T3 → T4 ──┬→ T5 [P]
          └→ T6 [P]
```

### Phase 3: Banco (Sequential — integração não é paralelizável)

```
T5 → T7 → T8 → T9 → T10 → T11 → T12
T6 ───────────────────────────→ T12
```

### Phase 4: Carga real (Sequential)

```
T12 → T13
```

---

## Task Breakdown

### T1: Scaffold do pacote Python

**What**: Criar o projeto `uv` com Python 3.12, dependências, ruff, pytest e a CLI com todos os subcomandos de AD-003.
**Where**: `pyproject.toml`, `.python-version`, `uv.lock`, `src/projeto_a/__init__.py`, `src/projeto_a/__main__.py`, `tests/unit/test_cli.py`
**Depends on**: None
**Reuses**: AD-006 do projeto-b
**Requirement**: INF-01

**Tools**:
- MCP: Context7 (`uv`, ruff `ANN`)
- Skill: NONE

**Done when**:
- [ ] `uv sync` instala pandas, numpy, scikit-learn, lifelines, sqlalchemy, `psycopg[binary]` e matplotlib, mais pytest, ruff e jupyter no grupo `dev`
- [ ] ruff configurado com `select = ["E", "F", "I", "UP", "B", "ANN"]` e pytest com o marcador `integration` registrado
- [ ] `python -m projeto_a --help` lista `baixar`, `carregar`, `variaveis`, `hipoteses`, `treinar`, `avaliar-teste`, `figuras` e `all`; comando não implementado sai com código 2
- [ ] Gate check passes: `uv run pytest -m "not integration" -q`
- [ ] Test count: 2 tests pass

**Tests**: unit
**Gate**: quick
**Commit**: `chore: scaffold uv project and CLI`

---

### T2: Makefile, `.env.example` e política de arquivos

**What**: Makefile só com delegação, `.env.example` com `DATABASE_URL` e o teste que barra dados versionados.
**Where**: `Makefile`, `.env.example`, `tests/unit/test_politica_arquivos.py`
**Depends on**: T1
**Reuses**: —
**Requirement**: INF-02, INF-04, INF-06

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] Alvos `all baixar carregar variaveis hipoteses treinar avaliar-teste figuras` chamam `uv run python -m projeto_a <alvo>`; `test` e `lint` chamam pytest e ruff
- [ ] O teste roda `git ls-files` e falha listando arquivos em `data/` ou `models/` ou com extensão `.zip`, `.gz` ou `.parquet`
- [ ] Gate check passes: `uv run pytest -m "not integration" -q`
- [ ] Test count: 4 tests pass (2 anteriores + caso limpo + caso com arquivo proibido)

**Tests**: unit
**Gate**: quick
**Commit**: `chore: add Makefile wrapper, env example and data policy test`

---

### T3: CI no GitHub Actions

**What**: Workflow com lint, testes unitários e testes de integração contra `postgres:17`.
**Where**: `.github/workflows/ci.yml`
**Depends on**: T2
**Reuses**: —
**Requirement**: INF-03

**Tools**:
- MCP: Context7 (`astral-sh/setup-uv`)
- Skill: NONE

**Done when**:
- [ ] Gatilho em `push` e `pull_request`; serviço `postgres:17` com healthcheck; `DATABASE_URL` apontando para ele
- [ ] Passos: `uv sync`, `ruff check`, `ruff format --check` e um único `pytest -q` com `DATABASE_URL` (um passo só com `-m integration` sairia com código 5 até a T7, quando surge o primeiro teste de integração)
- [ ] Primeiro push com o workflow verde no GitHub

**Tests**: none
**Gate**: build
**Commit**: `ci: add lint and test workflow with postgres service`

---

### T4: Módulo de configuração

**What**: Constantes, caminhos sobrescrevíveis por ambiente e `get_database_url()`.
**Where**: `src/projeto_a/config.py`, `tests/unit/test_config.py`
**Depends on**: T3
**Reuses**: `get_database_url` do design do projeto-a-reclamacoes
**Requirement**: INF-05

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] Constantes do design (`SEED = 42`, `PCT_PADRAO = 10`, `CODIGO_COMPRA = "C"`, ids dos datasets, `ANOS_OPERACOES`)
- [ ] `PROJETO_A_RAW_DIR` e `PROJETO_A_REPORTS_DIR` mudam os caminhos
- [ ] `get_database_url()` lê o ambiente ou o `.env`; sem valor, levanta `ConfigError` com a instrução
- [ ] Gate check passes: `uv run pytest -m "not integration" -q`
- [ ] Test count: 4 tests pass (2 do CLI + 2 da política) + 4 novos (valor do ambiente, valor do `.env`, ausente, caminhos sobrescritos)

**Tests**: unit
**Gate**: quick
**Commit**: `feat(config): add project constants and database url`

---

### T5: Bucket da amostra [P]

**What**: `bucket`, `na_amostra` e `validar_pct` conforme AMO-01.
**Where**: `src/projeto_a/amostra.py`, `tests/unit/test_amostra.py`
**Depends on**: T4
**Reuses**: —
**Requirement**: AMO-01, AMO-03, AMO-05

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] Valores de referência calculados pela fórmula da spec: `bucket("3") == 45`, `bucket("11") == 6`, `bucket("6") == 1234`, `bucket("2317") == 9009`
- [ ] `na_amostra("3", 10)` é verdadeiro; `na_amostra("6", 10)` é falso e `na_amostra("6", 20)` é verdadeiro; `na_amostra("2317", 20)` é falso
- [ ] Para 10.000 códigos sintéticos, a amostra de 10% está contida na de 20%
- [ ] `validar_pct(0)` e `validar_pct(101)` levantam `ValueError`
- [ ] Gate check passes: `uv run pytest -m "not integration" -q`
- [ ] Test count: 12 tests pass (8 anteriores + 4 novos)

**Tests**: unit
**Gate**: quick
**Commit**: `feat(amostra): add stable md5 sample bucket`

---

### T6: Download do portal [P]

**What**: `listar_recursos`, `selecionar`, `baixar` e `gravar_manifest`.
**Where**: `src/projeto_a/download.py`, `tests/unit/test_download.py`
**Depends on**: T4
**Reuses**: padrão `.part` do projeto-a-reclamacoes
**Requirement**: ING-01, ING-02, ING-03, ING-04, ING-05

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] `selecionar` escolhe só ZIP; nas operações, só os anos de `ANOS_OPERACOES` (um recurso de 2022 e um de 2027 no fixture ficam de fora)
- [ ] Arquivo existente com tamanho certo não gera requisição ao servidor falso
- [ ] Servidor que entrega bytes a menos duas vezes e certo na terceira: sucesso; sempre a menos: `DownloadError` depois de 3 tentativas, sem `.part` sobrando
- [ ] API com `success = false` ou status 500: `PortalError` com URL e status; arquivos existentes intactos
- [ ] Manifest com dataset, id, nome, url, size, last_modified e sha256, ordenado por nome
- [ ] Gate check passes: `uv run pytest -m "not integration" -q`
- [ ] Test count: 12 anteriores + 6 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(download): fetch CKAN zip resources with size check and manifest`

---

### T7: Schema, conexão e fixtures sintéticos

**What**: `sql/001_schema.sql`, `db.criar_engine` e `db.executar_sql`, o conftest de integração com schema por sessão e o gerador de ZIPs sintéticos.
**Where**: `sql/001_schema.sql`, `src/projeto_a/db.py`, `tests/integration/conftest.py`, `tests/fixtures/sintetico.py`, `tests/integration/test_schema.py`
**Depends on**: T5
**Reuses**: —
**Requirement**: AMO-02

**Tools**:
- MCP: Context7 (SQLAlchemy 2 com psycopg 3)
- Skill: NONE

**Done when**:
- [ ] Rodar o schema duas vezes não dá erro
- [ ] `bucket_amostra(codigo)` no SQL é igual a `amostra.bucket` para 1.000 códigos sintéticos e para os 5 códigos de referência da T5
- [ ] O gerador produz ZIPs com o cabeçalho real das duas bases (texto exato do design), sem dado real
- [ ] Gate check passes: `uv run pytest -q`
- [ ] Test count: 18 unitários + 2 de integração pass

**Tests**: integration
**Gate**: full
**Commit**: `feat(db): add schema, sample bucket function and synthetic fixtures`

---

### T8: COPY a partir do ZIP

**What**: `db.copiar_zip` com checagem de cabeçalho, de CSV único e de UTF-8.
**Where**: `src/projeto_a/db.py` (modify), `tests/integration/test_copiar_zip.py`
**Depends on**: T7
**Reuses**: API `cursor.copy` / `copy.write` do psycopg 3 (Context7)
**Requirement**: ING-06, ING-09

**Tools**:
- MCP: Context7 (`/psycopg/psycopg`)
- Skill: NONE

**Done when**:
- [ ] ZIP válido: número de linhas copiadas = linhas do CSV − 1
- [ ] Cabeçalho com coluna faltante e com coluna extra: `CargaError` citando as colunas, staging vazia
- [ ] ZIP com dois CSVs e ZIP sem CSV: `CargaError`
- [ ] CSV em Latin-1 com acento: `CargaError` e nada inserido
- [ ] Gate check passes: `uv run pytest -q`
- [ ] Test count: anteriores + 5 de integração pass

**Tests**: integration
**Gate**: full
**Commit**: `feat(db): stream zip csv into staging with COPY`

---

### T9: Tipagem das operações

**What**: `sql/010_tipar_operacoes.sql` (datas, vírgula decimal, família, domínios, filtro da amostra, contagem de inválidos) e a carga idempotente por arquivo.
**Where**: `sql/010_tipar_operacoes.sql`, `src/projeto_a/carga.py`, `tests/integration/test_tipar_operacoes.py`
**Depends on**: T8
**Reuses**: carga por `arquivo_origem` (projeto-a-reclamacoes)
**Requirement**: ING-07, ING-08, ING-10, QUA-06

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] `"13/05/2026"` vira `2026-05-13`; `"8903,20"` vira `8903.20`; linha com data `"31/02/2026"` fica fora e é contada na coluna `data_operacao`
- [ ] Só entram códigos com `bucket_amostra(codigo) < 100 × pct`
- [ ] "NTN-B1" → `ntnb1`; "Tesouro IGPM+ com Juros Semestrais" → `outros`; "Tesouro IPCA+ com Juros Semestrais" → `ipca`
- [ ] Linha com `tipo_operacao = 'X'` ou canal vazio fica fora e é contada; canal `"H\r"` vira `H`
- [ ] Valor da Operação zero ou negativo é mantido e contado
- [ ] Carregar o mesmo arquivo duas vezes dá a mesma contagem em `operacoes`
- [ ] Gate check passes: `uv run pytest -q`
- [ ] Test count: anteriores + 6 de integração pass

**Tests**: integration
**Gate**: full
**Commit**: `feat(carga): type operations with sample filter and title families`

---

### T10: Tipagem e limpeza do cadastro

**What**: `sql/011_tipar_investidores.sql` e `sql/020_limpar_cadastro.sql` (duplicatas exatas, idade `00*`, tabela `entidades`).
**Where**: `sql/011_tipar_investidores.sql`, `sql/020_limpar_cadastro.sql`, `src/projeto_a/carga.py` (modify), `tests/integration/test_cadastro.py`
**Depends on**: T9
**Reuses**: —
**Requirement**: LIM-01, LIM-02, LIM-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] Fixture com uma duplicata exata em dois arquivos anuais: 1 linha removida e contada
- [ ] Idade `"00*"` → `NULL` e contada; `"045"` → 45
- [ ] Código com uma linha de 1900 e outra normal → `pj`; código com gênero `N` → `caridade`; código com duas instituições → `pf` e 2 linhas em `investidores`
- [ ] Gate check passes: `uv run pytest -q`
- [ ] Test count: anteriores + 4 de integração pass

**Tests**: integration
**Gate**: full
**Commit**: `feat(carga): clean cadastro and classify entities`

---

### T11: Checagens e relatório de qualidade

**What**: `qualidade.py` e `sql/031` a `sql/036` com QUA-01 a QUA-05 e o CSV do relatório.
**Where**: `src/projeto_a/qualidade.py`, `sql/031_codigo_compra.sql` … `sql/036_selic_preco_zero.sql`, `tests/integration/test_qualidade.py`
**Depends on**: T10
**Reuses**: —
**Requirement**: QUA-01, QUA-02, QUA-03, QUA-04, QUA-05, AMO-04

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] Fixture com `C` mais caro em 95 de 100 pares: passa e grava 0,95; com 80 de 100: `ChecagemFalhou`; com 50 pares: `ChecagemFalhou` por poucos pares
- [ ] Data máxima 2026-10-31 com fim do alvo de teste 2026-11-30: `ChecagemFalhou` citando 2026-10-31
- [ ] Cobertura da ligação: fixture com 10 códigos amostrados, 8 no cadastro → 80% no total e por janela (janelas da tabela de AD-004 como constante até a feature 02)
- [ ] Título "Tesouro Novo XYZ" → `ChecagemFalhou` listando o nome
- [ ] Relatório com `pct`, sal, códigos amostrados por base e fração de Selic com preço zero
- [ ] Gate check passes: `uv run pytest -q`
- [ ] Test count: anteriores + 7 de integração pass

**Tests**: integration
**Gate**: full
**Commit**: `feat(qualidade): add data checks and load report`

---

### T12: Comandos `baixar` e `carregar`

**What**: Ligar `download` e `carga.carregar` à CLI, com os códigos de saída do design.
**Where**: `src/projeto_a/__main__.py` (modify), `tests/integration/test_cli.py`
**Depends on**: T6, T11
**Reuses**: —
**Requirement**: ING-01 a ING-09 (ponta a ponta), AMO-04, AMO-05

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] `carregar --pct 10` nos ZIPs sintéticos, duas vezes: mesmas contagens e mesmo relatório
- [ ] `carregar --pct 0`: código 1 sem tocar no banco
- [ ] `baixar` contra o HTTP falso: código 0 e manifest gravado; API fora: código 1 com a URL
- [ ] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- [ ] Test count: anteriores + 4 de integração pass

**Tests**: integration
**Gate**: build
**Commit**: `feat(cli): wire baixar and carregar commands`

---

### T13: Carga real

**What**: Rodar `baixar` e `carregar --pct 10` com os dados reais e registrar o resultado.
**Where**: `reports/qualidade_carga.csv`, `.specs/STATE.md` (Handoff)
**Depends on**: T12
**Reuses**: —
**Requirement**: QUA-01, QUA-02, QUA-03 (com dados reais)

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] Manifest com todos os ZIPs do cadastro e os 4 anos de operações
- [ ] `carregar` termina com QUA-01 e QUA-02 aprovadas e com o tempo registrado no relatório (meta: até 20 minutos)
- [ ] Se QUA-01 ou QUA-02 falhar: parar, registrar a falha no Handoff e propor ao usuário a mudança em AD-004 ou AD-005, sem contornar a checagem
- [ ] `reports/qualidade_carga.csv` versionado (só agregados)

**Tests**: none
**Gate**: build
**Commit**: `chore(data): record real load quality report`

---

## Parallel Execution Map

```
Phase 1 (Sequential):
  T1 ──→ T2 ──→ T3

Phase 2 (Parallel):
  T3 ──→ T4, then:
    ├── T5 [P]
    └── T6 [P]

Phase 3 (Sequential):
  T5 ──→ T7 ──→ T8 ──→ T9 ──→ T10 ──→ T11 ──→ T12 (also needs T6)

Phase 4 (Sequential):
  T12 ──→ T13
```

---

## Task Granularity Check

| Task | Scope | Status |
| ---- | ----- | ------ |
| T1: Scaffold | Projeto + CLI esqueleto | ⚠️ OK (configuração coesa) |
| T2: Makefile, env, política | 3 arquivos pequenos de infraestrutura | ⚠️ OK (coesos) |
| T3: CI | 1 arquivo | ✅ Granular |
| T4: config | 1 módulo | ✅ Granular |
| T5: amostra | 1 módulo | ✅ Granular |
| T6: download | 1 módulo | ✅ Granular |
| T7: schema + conexão + fixtures | 1 SQL + 2 funções + infraestrutura de teste | ⚠️ OK (pré-requisito comum dos testes de integração) |
| T8: copiar_zip | 1 função | ✅ Granular |
| T9: tipar operações | 1 SQL + 1 função | ✅ Granular |
| T10: cadastro | 2 SQL do mesmo fluxo | ⚠️ OK (coesos) |
| T11: checagens | 1 módulo + SQL das checagens | ⚠️ OK (coesos) |
| T12: CLI | 2 comandos | ✅ Granular |
| T13: carga real | Execução | ✅ Granular |

## Diagram-Definition Cross-Check

| Task | Depends On (task body) | Diagram Shows | Status |
| ---- | ---------------------- | ------------- | ------ |
| T1 | None | início | ✅ Match |
| T2 | T1 | T1 → T2 | ✅ Match |
| T3 | T2 | T2 → T3 | ✅ Match |
| T4 | T3 | T3 → T4 | ✅ Match |
| T5 | T4 | T4 → T5 | ✅ Match |
| T6 | T4 | T4 → T6 | ✅ Match |
| T7 | T5 | T5 → T7 | ✅ Match |
| T8 | T7 | T7 → T8 | ✅ Match |
| T9 | T8 | T8 → T9 | ✅ Match |
| T10 | T9 | T9 → T10 | ✅ Match |
| T11 | T10 | T10 → T11 | ✅ Match |
| T12 | T6, T11 | T11 → T12, T6 → T12 | ✅ Match |
| T13 | T12 | T12 → T13 | ✅ Match |

T5 e T6 dependem só de T4 e não um do outro: `[P]` válido.

## Test Co-location Validation

| Task | Code Layer Created/Modified | Matrix Requires | Task Says | Status |
| ---- | --------------------------- | --------------- | --------- | ------ |
| T1 | CLI + infra | unit | unit | ✅ OK |
| T2 | Infra + política de arquivos | unit | unit | ✅ OK |
| T3 | Infra (CI) | none | none | ✅ OK |
| T4 | Lógica pura (`config`) | unit | unit | ✅ OK |
| T5 | Lógica pura (`amostra`) | unit | unit | ✅ OK |
| T6 | Download | unit | unit | ✅ OK |
| T7 | SQL e acesso a dados | integration | integration | ✅ OK |
| T8 | SQL e acesso a dados | integration | integration | ✅ OK |
| T9 | SQL e acesso a dados | integration | integration | ✅ OK |
| T10 | SQL e acesso a dados | integration | integration | ✅ OK |
| T11 | SQL e acesso a dados | integration | integration | ✅ OK |
| T12 | CLI | integration | integration | ✅ OK |
| T13 | Nenhum código (execução com dados reais) | — | none | ✅ OK |

## Tools per task (to confirm before Execute)

MCPs disponíveis: Context7 (documentação de bibliotecas). Skills: `tlc-spec-driven` (fluxo), `ponytail` (mudança mínima). O uso por task está no campo **Tools** de cada uma; confirmar antes do Execute.
