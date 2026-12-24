# 02 — Variáveis e hipóteses — Tasks

## Execution Protocol (MANDATORY -- do not skip)

Implement these tasks with the `tlc-spec-driven` skill: **activate it by name and follow its Execute flow and Critical Rules.** Do not search for skill files by filesystem path. The skill is the source of truth for the full flow (per-task cycle, sub-agent delegation, adequacy review, Verifier, discrimination sensor).

**If the skill cannot be activated, STOP and tell the user — do not proceed without it.**

---

**Design**: `.specs/features/02-variaveis-hipoteses/design.md`
**Status**: Done (2026-12-23)

> **Nota de 2026-12-23**: as datas de corte e os valores de m deste arquivo seguem o primeiro calendário, com teste em 2026-05-31. O calendário atual está em AD-004 (`.specs/STATE.md`). O texto abaixo é o da época.

---

## Test Coverage Matrix

> Generated from project guidelines and spec — confirm before Execute. Guidelines found: PRD RNF03 ("teste automatizado no pytest") and RNF04, AD-001 and the test layout of feature 01 (`tests/unit`, `tests/integration`, marker `integration`).

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
| ---------- | ------------------ | -------------------- | ---------------- | ----------- |
| Lógica pura (`cortes`, `estatistica`, `sobrevivencia`) | unit | Todos os ramos; 1:1 com os ACs; casos conhecidos da spec com 4 casas | `tests/unit/test_*.py` | `uv run pytest -m "not integration" -q` |
| SQL de população, alvo, variáveis e auditoria (`sql/1xx`, `variaveis`) | integration (fixture escrito à mão) | Cada coluna da spec contra valor calculado à mão; todos os edge cases | `tests/integration/test_*.py` | `uv run pytest -m integration -q` |
| Vazamento | integration | VAZ-01 em todos os 5 cortes + controle positivo VAZ-02 | `tests/integration/test_vazamento.py` | `uv run pytest -m integration -q` |
| Hipóteses e CLI (`hipoteses`, `__main__`) | integration | Os três CSVs com colunas e valores do fixture; códigos de saída | `tests/integration/test_hipoteses.py`, `tests/integration/test_cli.py` | `uv run pytest -m integration -q` |
| Notebooks | none | — (executar do início ao fim com dados reais) | `notebooks/*.ipynb` | `uv run jupyter nbconvert --to notebook --execute <nb> --output <nb>` |

## Parallelism Assessment

| Test Type | Parallel-Safe? | Isolation Model | Evidence |
| --------- | -------------- | --------------- | -------- |
| unit | Yes | Funções puras | Padrão da feature 01 |
| integration | No | Um PostgreSQL compartilhado, schema por sessão | `tests/integration/conftest.py` (feature 01, T7) |

## Gate Check Commands

| Gate Level | When to Use | Command |
| ---------- | ----------- | ------- |
| Quick | Tasks só com testes unitários | `uv run pytest -m "not integration" -q` |
| Full | Tasks com integração (exige `DATABASE_URL`) | `uv run pytest -q` |
| Build | Fim de fase | `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` |

---

## Execution Plan

Pré-requisito: feature 01 concluída (tabelas `operacoes`, `investidores` e `entidades` e fixtures sintéticos).

### Phase 1: Lógica pura (Parallel OK)

```
┌→ T1 [P]
├→ T2 [P]
└→ T3 [P]
```

### Phase 2: Tabelas derivadas (Sequential — integração)

```
T1 → T4 → T5 → T6 → T7 → T8 → T9 → T10
```

### Phase 3: Vazamento (Sequential)

```
T10 → T11
```

### Phase 4: Hipóteses, CSVs reais e notebooks (Sequential)

```
T2, T3, T11 → T12 → T13 → T14
```

---

## Task Breakdown

### T1: Calendário de cortes [P]

**What**: `fim_do_mes`, `Corte`, `montar_cortes` e `CORTES`.
**Where**: `src/projeto_a/cortes.py`, `tests/unit/test_cortes.py`
**Depends on**: None (feature 01 concluída)
**Reuses**: —
**Requirement**: COR-01, COR-02, COR-03 (cobertura)

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `CORTES` igual às 5 linhas de AD-004 (papel, início do histórico e fim do alvo)
- [x] Os três exemplos de `fim_do_mes` do COR-02 passam
- [x] `montar_cortes(date(2026, 4, 30))` recua todos os cortes um mês e usa m = 16 em todos; padrão usa m = 17; primeiro início inclusivo é 2023-01-01 nos dois calendários
- [x] Cobertura que não permite 12 meses completos no primeiro corte levanta `CoberturaInsuficiente`, citando início necessário e disponível
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: anteriores + 5 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(cortes): add cut calendar with month-end windows`

---

### T2: Teste de duas proporções [P]

**What**: `two_proportion_test` com a interface de AD-009.
**Where**: `src/projeto_a/estatistica.py`, `tests/unit/test_estatistica.py`
**Depends on**: None (feature 01 concluída)
**Reuses**: interface do projeto-a-reclamacoes
**Requirement**: HIP-02

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `two_proportion_test(30, 100, 20, 100)` dá diferença 10,0000 p.p., z 1,6330, p 0,1025, IC [−1,9220; 21,9220] e h 0,2320 (4 casas)
- [x] Proporções iguais dão z 0 e p 1
- [x] `n1 == 0` dá `NaN` sem exceção
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: anteriores + 3 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(estatistica): add two-proportion z test with effect size`

---

### T3: Kaplan-Meier e log-rank [P]

**What**: `agrupar_raros`, `tabela_km` e `logrank`.
**Where**: `src/projeto_a/sobrevivencia.py`, `tests/unit/test_sobrevivencia.py`
**Depends on**: None (feature 01 concluída)
**Reuses**: lifelines
**Requirement**: HIP-05, HIP-06

**Tools**:
- MCP: Context7 (`/camdavidsonpilon/lifelines`)
- Skill: NONE

**Done when**:
- [x] Coorte de 4 investidores com eventos em 3, 5, 8 e 9 dias: S(4) = 0,75, IC [0,1279; 0,9605] e número em risco em t = 4 igual a 3
- [x] Exemplo do HIP-06: estatística 1,0800, p 0,5827 e 2 graus de liberdade (valores conferidos com lifelines 0.30.3)
- [x] `agrupar_raros` junta em `outros` os grupos com menos de 100; grupo vazio some da tabela
- [x] Um grupo só: `logrank` devolve estatística e p `NaN`, sem exceção
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: anteriores + 5 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(sobrevivencia): add Kaplan-Meier table and log-rank test`

---

### T4: Tabela de cortes no banco

**What**: `sql/100_cortes.sql`, `gravar_cortes` e a troca das constantes de janelas e fim do alvo de teste de `qualidade.py` por `CORTES`.
**Where**: `sql/100_cortes.sql`, `src/projeto_a/cortes.py` (modify), `src/projeto_a/qualidade.py` (modify), `tests/integration/test_cortes_db.py`
**Depends on**: T1
**Reuses**: `db.executar_sql`
**Requirement**: COR-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] A tabela `cortes` tem as mesmas datas de `CORTES`, com inícios de 3, 6 e 12 meses, `inicio_vencimentos` e m comum; roda nos calendários padrão e recuado
- [x] Conferir início e fim dos metadados antes de invalidar ou escrever. Carga de 2023-01-01 a 2026-10-31 passa com teste em abril. Ao voltar para maio com a mesma carga, `CoberturaInsuficiente` cita 2026-10-31 e 2026-11-30 e preserva tabelas e metadados. Conferir limite exato, ausência dos extremos e início insuficiente
- [x] Os testes de cobertura da ligação da feature 01 continuam verdes usando `CORTES`
- [x] Gate check passes: `uv run pytest -q`
- [x] Passam os testes de cobertura das janelas, da ligação e da troca de calendário

**Tests**: integration
**Gate**: full
**Commit**: `feat(cortes): persist cut calendar table`

---

### T5: População e alvo

**What**: `sql/110_populacao_alvo.sql`, `gravar_populacao` e os cenários escritos à mão no gerador sintético.
**Where**: `sql/110_populacao_alvo.sql`, `src/projeto_a/variaveis.py`, `tests/fixtures/sintetico.py` (modify), `tests/integration/test_populacao_alvo.py`
**Depends on**: T4
**Reuses**: fixtures da feature 01
**Requirement**: ALV-01, ALV-02, ALV-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Os 6 investidores do Independent Test da spec dão a população e o alvo esperados (compra no fim do alvo → 0; um dia depois → 1)
- [x] `pj` e sem cadastro ficam fora do modelo e nas contagens do relatório. Com 99 investidores num grupo, suprimir as métricas. Com 100, calcular em treino e validação. Exercitar elegíveis e sem cadastro
- [x] Em `populacao_cortes.csv`, o teste fica `pendente` e sem abandonos ou taxas, inclusive com 100 ou mais pessoas. Mudar somente compras após o corte de teste não altera o CSV nem revela agregados no log
- [x] Gate check passes: `uv run pytest -q`
- [x] Testes de fronteira, exclusões, grupos pequenos e ocultação do alvo passam

**Tests**: integration
**Gate**: full
**Commit**: `feat(variaveis): build population and target per cut`

---

### T6: Recência, frequência e valor

**What**: `sql/120_rfv.sql` com `dias_desde_ultima_compra`, `n_dias_compra_*` e `valor_compras_*`.
**Where**: `sql/120_rfv.sql`, `tests/integration/test_rfv.py`
**Depends on**: T5
**Reuses**: —
**Requirement**: VAR-01, VAR-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Cada coluna bate com o valor à mão para os 3 investidores do fixture
- [x] Duas linhas de compra no mesmo dia contam 1 em `n_dias_compra_*`; compra no corte dá recência 0
- [x] Sem compra em J_3 dá 0, não `NULL`; o Tesouro Selic com `valor_titulo = 0` soma o `valor_operacao`
- [x] Gate check passes: `uv run pytest -q`
- [x] Test count: anteriores + 4 novos pass

**Tests**: integration
**Gate**: full
**Commit**: `feat(variaveis): add recency, frequency and value features`

---

### T7: Diversidade, saídas e canal

**What**: `sql/121_diversidade_saidas_canal.sql`.
**Where**: `sql/121_diversidade_saidas_canal.sql`, `tests/integration/test_diversidade_saidas_canal.py`
**Depends on**: T6
**Reuses**: —
**Requirement**: VAR-01

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `n_tipos_titulo_12m`, as 5 participações, `n_dias_saida_12m`, `valor_saidas_12m` e `prop_homebroker_12m` batem com os valores à mão. Participações em [0, 1] somam 1 apenas com montante positivo
- [x] Compras em duas famílias de 100 e −20 ou de 100 e −100 dão participações 1 e 0 e totais líquidos 80 e 0. Só zero ou só negativas dão cinco zeros. Confirmar que essas compras contam na frequência e no alvo
- [x] Operações `D` não contam como saída; `R` conta
- [x] Gate check passes: `uv run pytest -q`
- [x] Passam os testes de composição, sinais, canal e saídas

**Tests**: integration
**Gate**: full
**Commit**: `feat(variaveis): add diversity, exits and channel features`

---

### T8: Valor a vencer

**What**: `sql/122_vencimentos.sql`.
**Where**: `sql/122_vencimentos.sql`, `tests/integration/test_vencimentos.py`
**Depends on**: T7
**Reuses**: —
**Requirement**: VAR-02

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Título comprado em J_m com vencimento dentro de (corte, fim do alvo] entra; vencimento um dia depois do fim do alvo não entra
- [x] Compra anterior ao início de J_m fica fora; conferir as fronteiras de m = 17 no padrão e m = 16 no recuado, mantendo m igual em todos os cortes
- [x] Saída maior que a compra no mesmo (título, vencimento) contribui 0
- [x] Gate check passes: `uv run pytest -q`
- [x] Test count: anteriores + 3 novos pass

**Tests**: integration
**Gate**: full
**Commit**: `feat(variaveis): add maturing value feature`

---

### T9: Relacionamento, perfil e auditoria

**What**: `sql/123_relacionamento_perfil.sql` e `sql/140_auditoria.sql`.
**Where**: `sql/123_relacionamento_perfil.sql`, `sql/140_auditoria.sql`, `tests/integration/test_perfil_auditoria.py`
**Depends on**: T8
**Reuses**: —
**Requirement**: VAR-04, VAR-05

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Código com 3 instituições, uma aberta depois do corte: `n_instituicoes = 2` e `dias_desde_adesao` pela mais antiga
- [x] Código só com adesão depois do corte: `dias_desde_adesao`, `uf` e `profissao` `NULL` e `n_instituicoes` 0
- [x] Estrangeiro: `uf = 'EX'` e região `Exterior`; idade `NULL`: faixa `ignorada`; idade 30 na extração com corte 3 anos antes: faixa 25–34
- [x] Gate check passes: `uv run pytest -q`
- [x] Test count: anteriores + 4 novos pass

**Tests**: integration
**Gate**: full
**Commit**: `feat(variaveis): add relationship, profile and audit tables`

---

### T10: `base_modelo` e comando `variaveis`

**What**: `sql/130_base_modelo.sql`, `FEATURES`, `PROIBIDAS`, `checar_colunas`, `construir`, `ler_base` e o comando `variaveis`.
**Where**: `sql/130_base_modelo.sql`, `src/projeto_a/variaveis.py` (modify), `src/projeto_a/__main__.py` (modify), `tests/integration/test_base_modelo.py`, `tests/unit/test_checar_colunas.py`
**Depends on**: T9
**Reuses**: `LeakageError` do projeto-a-reclamacoes
**Requirement**: VAR-05, VAZ-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `base_modelo` com uma linha por (corte, código), as 21 colunas de `FEATURES`, `papel` e `alvo`, sem colunas da auditoria
- [x] `checar_colunas` levanta `LeakageError` para cada uma das 10 colunas proibidas e aceita `FEATURES`
- [x] `python -m projeto_a variaveis` duas vezes no fixture dá tabelas idênticas; sem carga prévia, sai com código 1 e a instrução
- [x] A base guarda carga efetiva, cobertura, cortes, m, código de compra, FEATURES e as versões da carga e da base. Alterar SQL de tipagem ou remover `versao_carga` exige `carregar` antes de escrever. Falha no meio da construção deixa `base` ausente
- [x] `exigir_base_atual` pede `variaveis` após alteração de `sql/120_*.sql` com os mesmos nomes de colunas. Alterar apenas o README é permitido. Uma base antiga com calendário incompatível é recusada mesmo após uma tentativa de reconstrução sem escrita
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- [x] Test count: cobrir montagem, colunas proibidas, repetição, proveniência e falhas antes/depois da invalidação dos metadados

**Tests**: integration
**Gate**: build
**Commit**: `feat(variaveis): assemble model base and variaveis command`

---

### T11: Teste de vazamento por truncamento

**What**: O teste VAZ-01 e VAZ-02 nos 5 cortes do fixture.
**Where**: `tests/integration/test_vazamento.py`
**Depends on**: T10
**Reuses**: `variaveis.construir`
**Requirement**: VAZ-01, VAZ-02, VAZ-04

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Para cada corte: variáveis idênticas depois de apagar operações com data > corte e cadastro com adesão > corte, com `entidades` mantida
- [x] Controle positivo: o alvo vira 1 para todos depois do truncamento
- [x] Mutação manual (`<= c.corte` → `<= c.corte + 1` num SQL) faz o teste falhar (verificação feita e desfeita, sem commit da mutação)
- [x] Gate check passes: `uv run pytest -q`
- [x] Test count: anteriores + 5 novos pass (um por corte)

**Tests**: integration
**Gate**: full
**Commit**: `test(variaveis): add truncation-invariance leakage test`

---

### T12: Comando `hipoteses`

**What**: `sql/150_canal_predominante.sql`, `sql/160_coorte_km.sql`, `hipoteses.rodar` e o comando.
**Where**: `sql/150_canal_predominante.sql`, `sql/160_coorte_km.sql`, `src/projeto_a/hipoteses.py`, `src/projeto_a/__main__.py` (modify), `tests/integration/test_hipoteses.py`
**Depends on**: T2, T3, T11
**Reuses**: `two_proportion_test`, `tabela_km`, `logrank`
**Requirement**: HIP-01, HIP-03, HIP-04, HIP-05, HIP-06

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Canal predominante: 3 `H` e 1 `S` → `homebroker`; 2 e 2 → `misto`
- [x] `hipotese_canal.csv` com uma linha por corte de treino e `principal` verdadeiro só no último treino: 2025-05-31 no padrão e 2025-04-30 no calendário recuado
- [x] Coorte: adesão anterior à cobertura fica fora; duas compras no dia da primeira e nenhuma posterior até a validação → censura no corte de validação
- [x] Executar `variaveis` e `hipoteses` com teste em 2026-04-30: entrada na coorte termina em 2025-04-30, censura em 2025-10-31, compra em novembro de 2025 é ignorada e nenhum SQL mantém essas datas fixas
- [x] Com um canal de 99 e o outro de 100, suprimir a primeira taxa e todas as comparações. Com 100 em cada, publicar o teste. Inverter os canais e testar também n = 0
- [x] Em `km_sobrevivencia.csv`, grupos raros somando 99 formam `outros` suprimido e não participam do log-rank. Somando 100, entram nos dois CSVs. Com zero ou um grupo elegível, publicar a contagem e deixar vazios estatística, graus de liberdade e p
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- [x] Test count: cobrir calendários padrão e recuado, fronteiras de entrada/evento/censura e os CSVs da spec

**Tests**: integration
**Gate**: build
**Commit**: `feat(hipoteses): add channel test and Kaplan-Meier outputs`

---

### T13: Execução com dados reais

**What**: Atualizar a carga com as checagens da T4, depois executar `variaveis` e `hipoteses`. Versionar os quatro CSVs agregados antes de executar os notebooks.
**Where**: `reports/qualidade_carga.csv`, `reports/populacao_cortes.csv`, `reports/hipotese_canal.csv`, `reports/km_sobrevivencia.csv`, `reports/km_logrank.csv`, `.specs/STATE.md`
**Depends on**: T12
**Reuses**: ZIPs e manifesto verificados da feature 01
**Requirement**: ALV-03, HIP-03, HIP-05, HIP-06 (com dados reais)

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Refazer `carregar` após a mudança de `qualidade.py`. Gerar os quatro CSVs com dados reais e registrar tempos no log
- [x] Handoff contém somente taxas publicáveis de treino e validação. Conferir supressões e ausência de qualquer agregado do alvo de teste em CSVs, log e Handoff

**Tests**: none
**Gate**: build
**Commit**: `chore(reports): add population and training analyses before notebooks`

---

### T14: Notebooks de exploração e Kaplan-Meier

**What**: Escrever a narrativa curta a partir dos relatórios publicados na T13.
**Where**: `notebooks/01_exploracao.ipynb`, `notebooks/02_kaplan_meier.ipynb`
**Depends on**: T13
**Reuses**: CSVs reais da T13
**Requirement**: HIP-07

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Os dois notebooks rodam do início ao fim com `uv run jupyter nbconvert --to notebook --execute` lendo apenas os CSVs reais
- [x] Revisar as saídas. Nenhuma linha individual, taxa pendente ou reconstrução de grupo suprimido. A exploração usa apenas treino

**Tests**: none
**Gate**: build
**Commit**: `docs(notebooks): add exploration and Kaplan-Meier narrative`

---

## Parallel Execution Map

```
Phase 1 (Parallel):
  ├── T1 [P]
  ├── T2 [P]
  └── T3 [P]

Phase 2 (Sequential):
  T1 ──→ T4 ──→ T5 ──→ T6 ──→ T7 ──→ T8 ──→ T9 ──→ T10

Phase 3 (Sequential):
  T10 ──→ T11

Phase 4 (Sequential):
  T2, T3, T11 complete, then:
    T12 ──→ T13 ──→ T14
```

---

## Task Granularity Check

| Task | Scope | Status |
| ---- | ----- | ------ |
| T1: cortes | 1 módulo | ✅ Granular |
| T2: two_proportion_test | 1 função | ✅ Granular |
| T3: sobrevivencia | 3 funções pequenas do mesmo módulo | ⚠️ OK (coesas) |
| T4: tabela de cortes | 1 SQL + 1 função | ✅ Granular |
| T5: população e alvo | 1 SQL + 1 função de relatório | ✅ Granular |
| T6: RFV | 1 SQL | ✅ Granular |
| T7: diversidade, saídas e canal | 1 SQL | ✅ Granular |
| T8: vencimentos | 1 SQL | ✅ Granular |
| T9: perfil e auditoria | 2 SQL do mesmo cadastro | ⚠️ OK (coesos) |
| T10: base_modelo + comando | 1 SQL + módulo + comando | ⚠️ OK (montagem final) |
| T11: vazamento | 1 arquivo de teste | ✅ Granular |
| T12: hipoteses | 2 SQL + 1 módulo + comando | ⚠️ OK (um comando) |
| T13: dados reais | Execução | ✅ Granular |
| T14: notebooks | 2 notebooks | ⚠️ OK (narrativa) |

## Diagram-Definition Cross-Check

| Task | Depends On (task body) | Diagram Shows | Status |
| ---- | ---------------------- | ------------- | ------ |
| T1 | None | Phase 1 | ✅ Match |
| T2 | None | Phase 1 | ✅ Match |
| T3 | None | Phase 1 | ✅ Match |
| T4 | T1 | T1 → T4 | ✅ Match |
| T5 | T4 | T4 → T5 | ✅ Match |
| T6 | T5 | T5 → T6 | ✅ Match |
| T7 | T6 | T6 → T7 | ✅ Match |
| T8 | T7 | T7 → T8 | ✅ Match |
| T9 | T8 | T8 → T9 | ✅ Match |
| T10 | T9 | T9 → T10 | ✅ Match |
| T11 | T10 | T10 → T11 | ✅ Match |
| T12 | T2, T3, T11 | T2, T3, T11 → T12 | ✅ Match |
| T13 | T12 | T12 → T13 | ✅ Match |
| T14 | T13 | T13 → T14 | ✅ Match |

T1, T2 e T3 não dependem entre si: `[P]` válido.

## Test Co-location Validation

| Task | Code Layer Created/Modified | Matrix Requires | Task Says | Status |
| ---- | --------------------------- | --------------- | --------- | ------ |
| T1 | Lógica pura | unit | unit | ✅ OK |
| T2 | Lógica pura | unit | unit | ✅ OK |
| T3 | Lógica pura | unit | unit | ✅ OK |
| T4 | SQL | integration | integration | ✅ OK |
| T5 | SQL | integration | integration | ✅ OK |
| T6 | SQL | integration | integration | ✅ OK |
| T7 | SQL | integration | integration | ✅ OK |
| T8 | SQL | integration | integration | ✅ OK |
| T9 | SQL | integration | integration | ✅ OK |
| T10 | SQL + CLI | integration | integration | ✅ OK |
| T11 | Vazamento | integration | integration | ✅ OK |
| T12 | Hipóteses + CLI | integration | integration | ✅ OK |
| T13 | Nenhum código | — | none | ✅ OK |
| T14 | Notebooks | none | none | ✅ OK |

## Tools per task (to confirm before Execute)

MCPs disponíveis: Context7. Skills: `tlc-spec-driven`, `ponytail`. Uso por task no campo **Tools**; confirmar antes do Execute.
