# 04 — README e publicação — Tasks

## Execution Protocol (MANDATORY -- do not skip)

Implement these tasks with the `tlc-spec-driven` skill: **activate it by name and follow its Execute flow and Critical Rules.** Do not search for skill files by filesystem path. The skill is the source of truth for the full flow (per-task cycle, sub-agent delegation, adequacy review, Verifier, discrimination sensor).

**If the skill cannot be activated, STOP and tell the user — do not proceed without it.**

---

**Spec (com design inline)**: `.specs/features/04-readme-publicacao/spec.md`
**Status**: Draft

---

## Test Coverage Matrix

> Generated from project guidelines and spec — confirm before Execute.

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
| ---------- | ------------------ | -------------------- | ---------------- | ----------- |
| Figuras (`figuras`) | unit (CSVs mínimos em `tmp_path`) | Cada figura gerada; CSV ausente | `tests/unit/test_figuras.py` | `uv run pytest -m "not integration" -q` |
| Comando `all` | unit (etapas trocadas por funções falsas) | Ordem, parada no erro, `tempos.csv`, `--sem-download` | `tests/unit/test_all.py` | `uv run pytest -m "not integration" -q` |
| README | unit | Seções, imagens citadas, aviso da ODbL | `tests/unit/test_readme.py` | `uv run pytest -m "not integration" -q` |
| Pipeline inteiro | e2e (marcado também `integration`) | E2E-01 a E2E-03 | `tests/e2e/test_pipeline.py` | `uv run pytest -m e2e -q` |

## Parallelism Assessment

| Test Type | Parallel-Safe? | Isolation Model | Evidence |
| --------- | -------------- | --------------- | -------- |
| unit | Yes | `tmp_path`, funções falsas | Padrão das features anteriores |
| e2e | No | Schema próprio, mas um só PostgreSQL | Design inline da spec |

## Gate Check Commands

| Gate Level | When to Use | Command |
| ---------- | ----------- | ------- |
| Quick | Tasks só com testes unitários | `uv run pytest -m "not integration" -q` |
| Full | Task do ponta a ponta | `uv run pytest -q` |
| Build | Fim da feature | `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` |

---

## Execution Plan

Pré-requisito: feature 03 concluída, com os CSVs reais em `reports/`.

```
T1 → T2 → T3 → T4 → T5 → T6
```

---

## Task Breakdown

### T1: Figuras

**What**: `figuras.py` e o comando `figuras`.
**Where**: `src/projeto_a/figuras.py`, `src/projeto_a/__main__.py` (modify), `tests/unit/test_figuras.py`
**Depends on**: None (feature 03 concluída)
**Reuses**: `cortes.CORTES`
**Requirement**: FIG-01, FIG-02, FIG-03

**Tools**:
- MCP: Context7 (matplotlib)
- Skill: `dataviz` (cores, eixos e legendas antes da primeira linha de gráfico)

**Done when**:
- [ ] Com CSVs mínimos, os 5 PNGs são criados sem abrir conexão ao banco (o teste falha se `db.criar_engine` for chamado)
- [ ] CSV ausente: código 1 citando o arquivo e o comando
- [ ] Gate check passes: `uv run pytest -m "not integration" -q`
- [ ] Test count: anteriores + 6 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(figuras): generate README figures from report CSVs`

---

### T2: Comando `all`

**What**: Etapas em ordem, `--sem-download`, `tempos.csv` e cópia do manifest.
**Where**: `src/projeto_a/__main__.py` (modify), `tests/unit/test_all.py`
**Depends on**: T1
**Reuses**: comandos das features 01–03
**Requirement**: EXE-01, EXE-02, EXE-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] Ordem das 7 etapas conferida; erro na 3ª etapa para tudo e devolve o código dela
- [ ] `tempos.csv` com 7 linhas e `total_sem_download`; `manifest_dados.json` copiado
- [ ] `--sem-download` pula `baixar`; sem ZIPs, código 1
- [ ] Gate check passes: `uv run pytest -m "not integration" -q`
- [ ] Test count: anteriores + 4 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(cli): add all command with step timings`

---

### T3: Teste ponta a ponta no CI

**What**: `tests/e2e/test_pipeline.py` com schema próprio; o `pytest -q` do CI já o executa.
**Where**: `tests/e2e/test_pipeline.py`, `pyproject.toml` (marcador `e2e`)
**Depends on**: T2
**Reuses**: cenário volumoso de `tests/fixtures/sintetico.py`
**Requirement**: E2E-01, E2E-02, E2E-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] `all --sem-download` termina com código 0 e gera todos os CSVs, as 5 figuras e `tempos.csv`
- [ ] O schema próprio é apagado no fim; `public` sem tabelas novas
- [ ] O CI roda o teste a cada push e fica verde
- [ ] Gate check passes: `uv run pytest -q`
- [ ] Test count: anteriores + 1 novo pass

**Tests**: e2e
**Gate**: full
**Commit**: `test(e2e): run full pipeline on synthetic data in CI`

---

### T4: README

**What**: README completo com os números reais e o teste de estrutura.
**Where**: `README.md` (rewrite), `LICENSE`, `tests/unit/test_readme.py`
**Depends on**: T3
**Reuses**: `reports/*.csv` e `reports/figuras/*.png` reais
**Requirement**: DOC-01 a DOC-07, E2E-02

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] Primeiro parágrafo com PR-AUC dos dois, IC da diferença e captura com 10%, conferidos contra os CSVs
- [ ] Seções na ordem do DOC-02; limitações do DOC-04; glossário do DOC-05; aviso ODbL do DOC-07
- [ ] `LICENSE` MIT
- [ ] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- [ ] Test count: anteriores + 3 novos pass

**Tests**: unit
**Gate**: build
**Commit**: `docs(readme): write results, limitations, glossary and reproduction guide`

---

### T5: Reprodução do zero

**What**: Clonar numa pasta nova, usar um banco vazio e rodar `make all`.
**Where**: `.specs/STATE.md` (Handoff), `README.md` (tempos, se mudarem)
**Depends on**: T4
**Reuses**: —
**Requirement**: PUB-01

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] Com os mesmos sha256 do manifest: `metricas_teste.csv` igual ao versionado até a 4ª casa e registro intacto
- [ ] Com arquivos mais novos: a diferença e o caminho com `--nova-avaliacao` descritos no README
- [ ] Tempo total sem download anotado

**Tests**: none
**Gate**: build
**Commit**: `docs(readme): record clean-clone reproduction`

---

### T6: Publicação

**What**: Tornar o repositório público.
**Where**: GitHub (`m-marqx/projeto-a-tesouro-direto`)
**Depends on**: T5
**Reuses**: —
**Requirement**: PUB-02

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [ ] Teste de política de arquivos verde no `main`
- [ ] O usuário disse "sim" no chat para tornar público
- [ ] `gh repo edit m-marqx/projeto-a-tesouro-direto --visibility public --accept-visibility-change-consequences` executado e conferido com `gh repo view`

**Tests**: none
**Gate**: build
**Commit**: none (mudança no GitHub, não no código)

---

## Task Granularity Check

| Task | Scope | Status |
| ---- | ----- | ------ |
| T1: figuras | 1 módulo + comando | ⚠️ OK (5 funções do mesmo tipo) |
| T2: all | 1 comando | ✅ Granular |
| T3: ponta a ponta | 1 teste + CI | ✅ Granular |
| T4: README | 1 documento + teste | ✅ Granular |
| T5: reprodução | Execução | ✅ Granular |
| T6: publicação | 1 comando | ✅ Granular |

## Diagram-Definition Cross-Check

| Task | Depends On (task body) | Diagram Shows | Status |
| ---- | ---------------------- | ------------- | ------ |
| T1 | None | início | ✅ Match |
| T2 | T1 | T1 → T2 | ✅ Match |
| T3 | T2 | T2 → T3 | ✅ Match |
| T4 | T3 | T3 → T4 | ✅ Match |
| T5 | T4 | T4 → T5 | ✅ Match |
| T6 | T5 | T5 → T6 | ✅ Match |

T1 e T2 ficam em sequência porque os dois mexem em `src/projeto_a/__main__.py`.

## Test Co-location Validation

| Task | Code Layer Created/Modified | Matrix Requires | Task Says | Status |
| ---- | --------------------------- | --------------- | --------- | ------ |
| T1 | Figuras | unit | unit | ✅ OK |
| T2 | Comando `all` | unit | unit | ✅ OK |
| T3 | Pipeline inteiro | e2e | e2e | ✅ OK |
| T4 | README | unit | unit | ✅ OK |
| T5 | Nenhum código | — | none | ✅ OK |
| T6 | Nenhum código | — | none | ✅ OK |

## Tools per task (to confirm before Execute)

MCPs disponíveis: Context7. Skills: `tlc-spec-driven`, `ponytail`, `dataviz` (T1). Uso por task no campo **Tools**; confirmar antes do Execute.
