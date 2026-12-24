# 04 — README e publicação — Tasks

## Execution Protocol (MANDATORY -- do not skip)

Implement these tasks with the `tlc-spec-driven` skill: **activate it by name and follow its Execute flow and Critical Rules.** Do not search for skill files by filesystem path. The skill is the source of truth for the full flow (per-task cycle, sub-agent delegation, adequacy review, Verifier, discrimination sensor).

**If the skill cannot be activated, STOP and tell the user — do not proceed without it.**

---

**Spec (com design inline)**: `.specs/features/04-readme-publicacao/spec.md`
**Status**: Done (T1 a T6 em 2026-12-23; T7 em 2026-12-24)

**Segunda avaliação (corte de teste em 2025-12-31, 2026-12-23)**: as tarefas foram feitas na primeira avaliação, e o que depende dos dados foi refeito:
- T4: relatórios, figuras, tempos e manifesto da segunda avaliação, em `b46c75f`, sobre o código de `c213082`. A opção `--nova-avaliacao` foi usada ali com autorização do usuário, dada na sessão que mudou o corte.
- T5: README e `tests/unit/test_readme.py` em `0d23e8a`; notebooks em `e8a314b`.
- T6: clone de `e8a314b` com banco vazio, código 0 em 585,6 s sem o download. Registro intacto, com duas entradas. Tudo em `reports/` igual, menos `tempos.csv`.

---

## Test Coverage Matrix

> Generated from project guidelines and spec — confirm before Execute.

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
| ---------- | ------------------ | -------------------- | ---------------- | ----------- |
| Figuras (`figuras`) | unit (CSVs mínimos em `tmp_path`) | Cada figura gerada; CSV ausente | `tests/unit/test_figuras.py` | `uv run pytest -m "not integration" -q` |
| Comando `all` e publicação | unit (etapas falsas e diretórios temporários) | Ordem, tempos, modo local, falhas na promoção e retomada | `tests/unit/test_all.py`, `tests/unit/test_publicacao.py` | `uv run pytest -m "not integration" -q` |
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
T1 → T2 → T3 → T4 → T5 → T6 → T7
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
- [x] Com CSVs mínimos, os 5 PNGs são criados sem abrir conexão ao banco (o teste falha se `db.criar_engine` for chamado)
- [x] CSV ausente devolve código 1 citando arquivo e comando. Curvas omitem grupos suprimidos e valores pendentes. Sem grupo elegível o PNG indica a supressão e não representa os valores como zeros
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Passam casos de figuras, supressão e CSV ausente

**Tests**: unit
**Gate**: quick
**Commit**: `feat(figuras): generate README figures from report CSVs`

---

### T2: Comando `all`

**What**: Etapas em ordem, diretórios isolados, registro durável, promoção do conjunto, `--sem-download`, `--nova-avaliacao`, tempos e cópia do manifesto.
**Where**: `src/projeto_a/__main__.py`, `src/projeto_a/publicacao.py`, `tests/unit/test_all.py`, `tests/unit/test_publicacao.py`
**Depends on**: T1
**Reuses**: comandos das features 01–03
**Requirement**: EXE-01, EXE-02, EXE-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Ordem das 7 etapas conferida. Erro na 3ª etapa para o fluxo e devolve seu código. Todas recebem destinos isolados, exceto o registro persistente
- [x] `tempos.csv` com 7 linhas e `total_sem_download`. Manifesto da carga copiado mesmo se o manifesto bruto mudar depois
- [x] `--sem-download` pula `baixar` e registra zero segundos. Validar ZIPs e manifesto. Repassar `--nova-avaliacao` apenas quando informada
- [x] Simular falha em cada etapa e no meio da promoção. Conferir por hash os relatórios, modelos e figuras anteriores e a ausência de saídas novas parciais. Recuperar promoção interrompida sem desfazer registro ou entrada já concluída
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Passam os testes de ordem, isolamento, promoção, recuperação e registro

**Tests**: unit
**Gate**: quick
**Commit**: `feat(cli): add all command with step timings`

---

### T3: Teste ponta a ponta no CI

**What**: `tests/e2e/test_pipeline.py` com schema próprio; o `pytest -q` do CI já o executa.
**Where**: `tests/e2e/test_pipeline.py`, `pyproject.toml` (marcador `e2e`)
**Depends on**: T2
**Reuses**: cenário volumoso de `tests/fixtures/sintetico.py`
**Requirement**: E2E-01, E2E-02, E2E-03, EXE-01, EXE-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Gerar ZIPs sintéticos com `manifest.json` e hashes correspondentes. `all --sem-download` retorna 0 em subprocesso e gera os CSVs, cinco figuras, modelos, tempos, manifesto idêntico e uma entrada completa. Verificar as figuras citadas no README
- [x] Sem ZIP, sem manifesto e com hash divergente, obter código 1 antes de tocar nas tabelas ou saídas
- [x] Após publicar A, alterar só os dados de teste e atualizar o manifesto sintético. Sem autorização, B é recusado e todos os hashes de A permanecem. Com `--nova-avaliacao` e falha simulada nas figuras, apenas o registro muda, com entrada B incompleta. Retomar B sem a opção conclui essa entrada e publica o conjunto, sem duplicação
- [x] O schema próprio é apagado no fim; `public` sem tabelas novas
- [x] O CI roda o teste a cada push e fica verde
- [x] Gate check passes: `uv run pytest -q`
- [x] Passam a reprodução sintética, os casos de recusa e a retomada da avaliação

**Tests**: e2e
**Gate**: full
**Commit**: `test(e2e): run full pipeline on synthetic data in CI`

---

### T4: Gerar e versionar os artefatos reais

**What**: Rodar `uv run python -m projeto_a all --sem-download` nos ZIPs da avaliação da feature 03, com o registro já concluído e sem `--nova-avaliacao`.
**Where**: `reports/figuras/*.png`, `reports/manifest_dados.json`, `reports/tempos.csv` e relatórios agregados em `reports/`
**Depends on**: T3
**Reuses**: Registro, manifesto local e CSVs da feature 03
**Requirement**: FIG-01, FIG-03, EXE-02, PUB-01

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**
- [x] As referências reproduzem com a tolerância de AVA-01 e o registro permanece idêntico. Se os insumos não coincidirem, investigar antes de publicar
- [x] Cinco PNGs reais, tempos, manifesto e todos os CSVs citáveis versionados. Conferir AD-008, ausência de arquivos individuais e de modelos no git
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`

**Tests**: none
**Gate**: build
**Commit**: `chore(reports): publish verified figures, input manifest and timings`

---

### T5: README

**What**: README completo com os números reais e o teste de estrutura.
**Where**: `README.md` (rewrite), `LICENSE`, `tests/unit/test_readme.py`
**Depends on**: T4
**Reuses**: `reports/*.csv` e `reports/figuras/*.png` reais
**Requirement**: DOC-01 a DOC-07, E2E-02

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Primeiro parágrafo com o escolhido, o par principal concorrente − recência, IC de PR-AUC e captura do escolhido conferidos contra os CSVs. Testar também o texto quando a recência vence
- [x] Ordem do DOC-02, fontes por número, glossário, reprodução e aviso ODbL. Incluir limitações, supressões, decisão de calibração na validação e desvios observados no teste. Checar o exemplo com 0,04 na validação e 0,08 no teste
- [x] `LICENSE` MIT
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- [x] Passam os testes de estrutura, cenários de escolha e calibração, imagens e licença

**Tests**: unit
**Gate**: build
**Commit**: `docs(readme): write results, limitations, glossary and reproduction guide`

---

### T6: Reprodução do zero

**What**: Clonar numa pasta nova, conferir os artefatos antes de executar o projeto, usar um banco vazio e rodar `make all`.
**Where**: `.specs/STATE.md` (Handoff), `README.md` (tempos, se mudarem)
**Depends on**: T5
**Reuses**: —
**Requirement**: PUB-01

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Antes de rodar o pipeline, verificar no clone os CSVs citados, cinco PNGs, tempos, manifesto e registro versionados na entrega
- [x] Com os mesmos arquivos, amostra, calendário e pipeline/dependências: contexto idêntico; validação e teste iguais às referências com `atol=1e-4`, `rtol=0`, chaves/contagens/ausências iguais; registro intacto, inclusive após acrescentar CLI `all`, figuras, configuração de pytest e documentação desta feature
- [x] Com arquivos mais novos, inclusive revisão só no período de teste: contexto diferente exige `--nova-avaliacao`; proveniência, tolerância separada e caminho de reprodução descritos no README
- [x] Tempo total sem download anotado

**Tests**: none
**Gate**: build
**Commit**: `docs(readme): record clean-clone reproduction`

---

### T7: Publicação

**What**: Tornar o repositório público.
**Where**: GitHub (`m-marqx/projeto-a-tesouro-direto`)
**Depends on**: T6
**Reuses**: —
**Requirement**: PUB-02

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Teste de política de arquivos verde no `main` (`15d1e34`, https://github.com/m-marqx/projeto-a-tesouro-direto/actions/runs/51637912450)
- [x] O usuário disse "sim" no chat para tornar público (2026-12-24)
- [x] `gh repo edit m-marqx/projeto-a-tesouro-direto --visibility public --accept-visibility-change-consequences` executado e conferido com `gh repo view`

**Tests**: none
**Gate**: build
**Commit**: none (mudança no GitHub, não no código)

---

## Task Granularity Check

| Task | Scope | Status |
| ---- | ----- | ------ |
| T1: figuras | 1 módulo + comando | ⚠️ OK (5 funções do mesmo tipo) |
| T2: all | Orquestração e promoção de arquivos | ⚠️ OK (uma execução) |
| T3: ponta a ponta | Cenários sintéticos + CI | ✅ Granular |
| T4: artefatos reais | Execução no conjunto de referência | ✅ Granular |
| T5: README | 1 documento + teste | ✅ Granular |
| T6: reprodução | Execução | ✅ Granular |
| T7: publicação | 1 comando | ✅ Granular |

## Diagram-Definition Cross-Check

| Task | Depends On (task body) | Diagram Shows | Status |
| ---- | ---------------------- | ------------- | ------ |
| T1 | None | início | ✅ Match |
| T2 | T1 | T1 → T2 | ✅ Match |
| T3 | T2 | T2 → T3 | ✅ Match |
| T4 | T3 | T3 → T4 | ✅ Match |
| T5 | T4 | T4 → T5 | ✅ Match |
| T6 | T5 | T5 → T6 | ✅ Match |
| T7 | T6 | T6 → T7 | ✅ Match |

T1 e T2 ficam em sequência porque os dois mexem em `src/projeto_a/__main__.py`.

## Test Co-location Validation

| Task | Code Layer Created/Modified | Matrix Requires | Task Says | Status |
| ---- | --------------------------- | --------------- | --------- | ------ |
| T1 | Figuras | unit | unit | ✅ OK |
| T2 | Comando `all` | unit | unit | ✅ OK |
| T3 | Pipeline inteiro | e2e | e2e | ✅ OK |
| T4 | Artefatos reais | — | none | ✅ OK |
| T5 | README | unit | unit | ✅ OK |
| T6 | Nenhum código | — | none | ✅ OK |
| T7 | Nenhum código | — | none | ✅ OK |

## Tools per task (to confirm before Execute)

MCPs disponíveis: Context7. Skills: `tlc-spec-driven`, `ponytail`, `dataviz` (T1). Uso por task no campo **Tools**; confirmar antes do Execute.
