# 01 — Dados e amostra — Tasks

## Execution Protocol (MANDATORY -- do not skip)

Implement these tasks with the `tlc-spec-driven` skill: **activate it by name and follow its Execute flow and Critical Rules.** Do not search for skill files by filesystem path. The skill is the source of truth for the full flow (per-task cycle, sub-agent delegation, adequacy review, Verifier, discrimination sensor).

**If the skill cannot be activated, STOP and tell the user — do not proceed without it.**

---

**Design**: `.specs/features/01-dados-amostra/design.md`
**Status**: Done (2026-12-22)

> **Nota de 2026-12-23**: as datas de corte deste arquivo seguem o primeiro calendário, com teste em 2026-05-31. O calendário atual está em AD-004 (`.specs/STATE.md`). O texto abaixo é o da época.

---

## Test Coverage Matrix

> Generated from project guidelines and spec — confirm before Execute. Guidelines found: PRD RNF03, RNF04 ("teste automatizado no pytest", "CI com lint e testes a cada push") and AD-001. The repo has no tests yet, so the strong defaults apply.

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
| ---------- | ------------------ | -------------------- | ---------------- | ----------- |
| Lógica pura (`config`, `amostra`, `versoes`) | unit | Todos os ramos; 1:1 com os ACs; todo edge case listado | `tests/unit/test_*.py` | `uv run pytest -m "not integration" -q` |
| Download (`download`) | unit (HTTP falso em `localhost`, `http.server` numa thread, porta 0) | Seleção, reutilização por versão/conteúdo, atualização de mesmo tamanho, retomada, 3 tentativas sem progresso, falha da API, manifest | `tests/unit/test_download.py` | `uv run pytest -m "not integration" -q` |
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
- [x] `uv sync` instala pandas, numpy, scikit-learn, lifelines, sqlalchemy, `psycopg[binary]` e matplotlib, mais pytest, ruff e jupyter no grupo `dev`
- [x] ruff configurado com `select = ["E", "F", "I", "UP", "B", "ANN"]` e pytest com o marcador `integration` registrado
- [x] `python -m projeto_a --help` lista `baixar`, `carregar`, `variaveis`, `hipoteses`, `treinar`, `avaliar-teste`, `figuras` e `all`; comando não implementado sai com código 2
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: 2 tests pass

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
- [x] Alvos `all baixar carregar variaveis hipoteses treinar avaliar-teste figuras` chamam `uv run python -m projeto_a <alvo>`; `test` e `lint` chamam pytest e ruff
- [x] O teste roda `git ls-files` e falha listando arquivos em `data/` ou `models/` ou com extensão `.zip`, `.gz` ou `.parquet`
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: 4 tests pass (2 anteriores + caso limpo + caso com arquivo proibido)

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
- [x] Gatilho em `push` e `pull_request`; serviço `postgres:17` com healthcheck; `DATABASE_URL` apontando para ele
- [x] Passos: `uv sync`, `ruff check`, `ruff format --check` e um único `pytest -q` com `DATABASE_URL` (um passo só com `-m integration` sairia com código 5 até a T7, quando surge o primeiro teste de integração)
- [x] Primeiro push com o workflow verde no GitHub

**Tests**: none
**Gate**: build
**Commit**: `ci: add lint and test workflow with postgres service`

---

### T4: Módulo de configuração

**What**: Constantes, os três diretórios sobrescrevíveis por ambiente e `get_database_url()`.
**Where**: `src/projeto_a/config.py`, `tests/unit/test_config.py`
**Depends on**: T3
**Reuses**: `get_database_url` do design do projeto-a-reclamacoes
**Requirement**: INF-05

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Constantes do design (`SEED = 42`, `PCT_PADRAO = 10`, `CODIGO_COMPRA = "C"`, ids dos datasets, `ANOS_OPERACOES`)
- [x] `PROJETO_A_RAW_DIR`, `PROJETO_A_REPORTS_DIR` e `PROJETO_A_MODELS_DIR` mudam os caminhos correspondentes
- [x] `get_database_url()` lê o ambiente ou o `.env`; sem valor, levanta `ConfigError` com a instrução
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: 4 tests pass (2 do CLI + 2 da política) + 4 novos (valor do ambiente, valor do `.env`, ausente, caminhos sobrescritos)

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
- [x] Valores de referência calculados pela fórmula da spec: `bucket("3") == 45`, `bucket("11") == 6`, `bucket("6") == 1234`, `bucket("2317") == 9009`
- [x] `na_amostra("3", 10)` é verdadeiro; `na_amostra("6", 10)` é falso e `na_amostra("6", 20)` é verdadeiro; `na_amostra("2317", 20)` é falso
- [x] Para 10.000 códigos sintéticos, a amostra de 10% está contida na de 20%
- [x] `validar_pct(0)` e `validar_pct(101)` levantam `ValueError`
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: 12 tests pass (8 anteriores + 4 novos)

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
- [x] `selecionar` escolhe só ZIP; nas operações, só os anos de `ANOS_OPERACOES` (um recurso de 2022 e um de 2027 no fixture ficam de fora)
- [x] Arquivo existente com id, URL, size e last_modified iguais ao manifest anterior e tamanho/sha256 locais corretos não gera requisição de conteúdo
- [x] Conteúdo remoto e last_modified mudam, mas o tamanho é igual: baixa de novo e atualiza o sha256; manifest ausente, last_modified ausente ou sha256 local divergente também exigem download
- [x] Servidor que corta a transferência: continua de onde parou, sem limite enquanto avança; 3 tentativas seguidas sem progresso: `DownloadError`, sem `.part` sobrando
- [x] Servidor que ignora `Range`, responde de outra posição, não manda ETag ou troca de versão entre tentativas: recomeça do zero, sem misturar bytes; ZIP do tamanho certo com CRC errado é recusado
- [x] API com `success = false` ou status 500: `PortalError` com URL e status; arquivos existentes intactos
- [x] Manifest com dataset, id, nome, url, size, last_modified e sha256, ordenado por nome; falha na atualização preserva o manifest e o arquivo anterior sem associar metadados novos a bytes antigos
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: cobrir todos os cenários acima, incluindo atualização de mesmo tamanho e falha antes da substituição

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
- [x] Rodar o schema duas vezes não dá erro
- [x] `bucket_amostra(codigo)` no SQL é igual a `amostra.bucket` para 1.000 códigos sintéticos e para os 4 códigos de referência da T5
- [x] O gerador produz ZIPs com os dois cabeçalhos exatos do design, sem dado real, e `manifest.json` no formato de ING-04, com sha256 dos ZIPs gerados. Permite variantes sem manifesto, com ano ausente e com hash inválido
- [x] Gate check passes: `uv run pytest -q`
- [x] Test count: unitários anteriores + 2 de integração pass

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
- [x] ZIP válido: número de linhas copiadas = linhas do CSV − 1
- [x] Cabeçalhos com falta, excesso ou troca de posição (inclusive `Valor do Titulo` e `Valor da Operacao`) causam `CargaError` antes do `COPY`, citando o arquivo, as diferenças e a primeira posição divergente. Testar os dois layouts e conferir que nada foi copiado
- [x] ZIP com dois CSVs e ZIP sem CSV: `CargaError`
- [x] CSV em Latin-1 com acento: `CargaError` e nada inserido
- [x] Gate check passes: `uv run pytest -q`
- [x] Testes dos dois layouts, troca de ordem, quantidade de CSVs e codificação passam

**Tests**: integration
**Gate**: full
**Commit**: `feat(db): stream zip csv into staging with COPY`

---

### T9: Tipagem das operações

**What**: `sql/010_tipar_operacoes.sql` (datas, vírgula decimal, família, domínios, filtro da amostra, contagem de inválidos), função SQL `familia_titulo`, QUA-04 na staging e carga idempotente por arquivo.
**Where**: `sql/001_schema.sql` (modify), `sql/010_tipar_operacoes.sql`, `sql/035_familias.sql`, `src/projeto_a/carga.py`, `src/projeto_a/qualidade.py`, `tests/integration/test_tipar_operacoes.py`
**Depends on**: T8
**Reuses**: carga por `arquivo_origem` (projeto-a-reclamacoes)
**Requirement**: ING-07, ING-08, ING-10, QUA-04, QUA-06

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `"13/05/2026"` vira `2026-05-13`; `"8903,20"` vira `8903.20`; linha com data `"31/02/2026"` fica fora e é contada na coluna `data_operacao`
- [x] Só entram códigos com `bucket_amostra(codigo) < 100 × pct`
- [x] "NTN-B1" → `ntnb1`; "Tesouro IGPM+ com Juros Semestrais" → `outros`; "Tesouro IPCA+ com Juros Semestrais" → `ipca`
- [x] Título desconhecido no arquivo substituto: `ChecagemFalhou` cita arquivo e nome antes do `DELETE`/`INSERT`; as operações anteriores ficam intactas, sem erro genérico de `NOT NULL`
- [x] Linha com `tipo_operacao = 'X'` ou canal vazio fica fora e é contada; canal `"H\r"` vira `H`
- [x] Valor da Operação zero ou negativo é mantido e contado
- [x] Carregar o mesmo arquivo duas vezes dá a mesma contagem em `operacoes`
- [x] Gate check passes: `uv run pytest -q`
- [x] Test count: anteriores + 7 de integração pass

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
- [x] Fixture com uma duplicata exata em dois arquivos anuais: 1 linha removida e contada
- [x] Idade `"00*"` → `NULL` e contada; `"045"` → 45
- [x] Código com uma linha de 1900, gênero `N` e "Não se aplica" → `pj`; código com só parte dos sinais → `pf`, com a adesão de 1900 nula (AD-013); código com duas instituições → `pf` e 2 linhas em `investidores`
- [x] Gate check passes: `uv run pytest -q`
- [x] Test count: anteriores + 4 de integração pass

**Tests**: integration
**Gate**: full
**Commit**: `feat(carga): clean cadastro and classify entities`

---

### T11: Checagens e relatório de qualidade

**What**: Completar `qualidade.py` e `sql/031` a `sql/036` com QUA-01 a QUA-05 e o CSV do relatório, reutilizando a QUA-04 já implementada na T9.
**Where**: `src/projeto_a/qualidade.py`, `src/projeto_a/privacidade.py`, `sql/031_codigo_compra.sql` … `sql/036_selic_preco_zero.sql`, `tests/integration/test_qualidade.py`
**Depends on**: T10
**Reuses**: —
**Requirement**: QUA-01, QUA-02, QUA-03, QUA-04, QUA-05, AMO-04

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Fixture com `C` mais caro em 95 de 100 pares: passa e grava 0,95; com 80 de 100: `ChecagemFalhou`; com 50 pares: `ChecagemFalhou` por poucos pares
- [x] Data máxima nula ou 2026-10-31 para fim do alvo de teste 2026-11-30 causa `ChecagemFalhou`. Data suficiente é devolvida pela checagem e registrada no CSV
- [x] Cobertura da ligação com 10 códigos amostrados e 8 ligados calcula 80% internamente. Verificar supressão no CSV com 99 códigos e publicação de 80% com 80 de 100 no total e por janela (AD-008)
- [x] Fluxo completo com título "Tesouro Novo XYZ" → `ChecagemFalhou` na staging listando arquivo e nome, antes de inserir
- [x] Relatório com `pct`, sal, códigos amostrados por base e fração de Selic com preço zero
- [x] Gate check passes: `uv run pytest -q`
- [x] Passam os casos de preço, cobertura, supressão, títulos e relatório

**Tests**: integration
**Gate**: full
**Commit**: `feat(qualidade): add data checks and load report`

---

### T12: Comandos `baixar` e `carregar`

**What**: Ligar `download` e `carga.carregar` à CLI, reconciliar as origens e gravar cobertura e versão do lote.
**Where**: `src/projeto_a/__main__.py`, `src/projeto_a/carga.py`, `src/projeto_a/versoes.py`, `tests/integration/test_cli.py`, `tests/unit/test_versoes.py`
**Depends on**: T6, T11
**Reuses**: —
**Requirement**: ING-01 a ING-09 (ponta a ponta), AMO-04, AMO-05, QUA-02

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `carregar --pct 10` nos ZIPs sintéticos, duas vezes, gera as mesmas contagens e o mesmo CSV. A duração fica no log separado
- [x] `metadados_pipeline['carga']` registra manifesto verificado, pct, sal, início e fim de cobertura e `versao_carga`. Manifesto ausente, sha256 divergente, ano obrigatório ausente ou origem ambígua falha antes de alterar dados ou metadados
- [x] Carregar A e depois B com ZIP renomeado, remoção de linha e uma origem obsoleta no cadastro. Comparar as duas tabelas tipadas, cadastro limpo, entidades, somas e relatório com B em banco vazio e com a repetição de B. Repetir com A interrompido e sem metadados válidos
- [x] Alterar SQL de tipagem muda `versao_carga`. Alterar só README ou LF/CRLF mantém a versão. Uma alteração durante a carga impede publicar metadados
- [x] Iniciar nova carga invalida as entradas `carga` e `base`; falha no meio não publica metadados de carga completa, mesmo que arquivos anteriores já tenham sido carregados
- [x] `carregar --pct 0`: código 1 sem tocar no banco
- [x] `baixar` contra o HTTP falso: código 0 e manifest gravado; API fora: código 1 com a URL
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- [x] Passam as verificações de versão, reconciliação, idempotência e erros da CLI

**Tests**: unit + integration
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
- [x] Manifest com todos os ZIPs do cadastro e os 4 anos de operações
- [x] `carregar` termina com QUA-01 e QUA-02 aprovadas e registra a duração no log e no Handoff (meta de até 20 minutos). O CSV de qualidade não inclui tempos
- [x] Se QUA-01 ou QUA-02 falhar: parar, registrar a falha no Handoff e propor ao usuário a mudança em AD-004 ou AD-005, sem contornar a checagem
- [x] `reports/qualidade_carga.csv` versionado (só agregados)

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
| T9: tipar operações | Tipagem, mapeamento SQL compartilhado e checagem prévia de famílias | ⚠️ OK (mesmo fluxo de validação e carga) |
| T10: cadastro | 2 SQL do mesmo fluxo | ⚠️ OK (coesos) |
| T11: checagens | Qualidade, supressão e SQL das checagens | ⚠️ OK (publicação do relatório) |
| T12: CLI e lote | Orquestração, reconciliação e controle de versão | ⚠️ OK (uma carga) |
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
| T12 | Versões, reconciliação e CLI | unit + integration | unit + integration | ✅ OK |
| T13 | Nenhum código (execução com dados reais) | — | none | ✅ OK |

## Tools per task (to confirm before Execute)

MCPs disponíveis: Context7 (documentação de bibliotecas). Skills: `tlc-spec-driven` (fluxo), `ponytail` (mudança mínima). O uso por task está no campo **Tools** de cada uma; confirmar antes do Execute.
