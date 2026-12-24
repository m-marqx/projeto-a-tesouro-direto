# 03 — Modelos e avaliação — Tasks

## Execution Protocol (MANDATORY -- do not skip)

Implement these tasks with the `tlc-spec-driven` skill: **activate it by name and follow its Execute flow and Critical Rules.** Do not search for skill files by filesystem path. The skill is the source of truth for the full flow (per-task cycle, sub-agent delegation, adequacy review, Verifier, discrimination sensor).

**If the skill cannot be activated, STOP and tell the user — do not proceed without it.**

---

**Design**: `.specs/features/03-modelos-avaliacao/design.md`
**Status**: Done (2026-12-23)

> **Nota de 2026-12-23**: as datas de corte deste arquivo seguem o primeiro calendário, com teste em 2026-05-31. O calendário atual está em AD-004 (`.specs/STATE.md`). O texto abaixo é o da época.

---

## Test Coverage Matrix

> Generated from project guidelines and spec — confirm before Execute. Guidelines found: PRD RNF03/RNF04, AD-001, AD-009 and the test layout of features 01–02.

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
| ---------- | ------------------ | -------------------- | ---------------- | ----------- |
| Métricas e auditoria (`avaliacao`) | unit | Casos conhecidos da spec com 4 casas; todos os edge cases | `tests/unit/test_avaliacao*.py` | `uv run pytest -m "not integration" -q` |
| Modelos e escolha (`modelos`) | unit (dados sintéticos em memória) | Valores monetários negativos; quatro pares de parâmetros; regra de escolha nos limites; identidade do contexto completo | `tests/unit/test_modelos.py` | `uv run pytest -m "not integration" -q` |
| Treino e estabilidade (`treino.treinar`, `treino.estabilidade`) | unit (DataFrame sintético com sinal plantado) | MOD-01 a MOD-04, MOD-06, EST-01; inspeção das linhas de ajuste e mutação dos alvos de validação | `tests/unit/test_treino.py` | `uv run pytest -m "not integration" -q` |
| Cascas com banco e CLI (`rodar_treino`, `rodar_avaliacao`, `__main__`) | integration (cenário volumoso do gerador sintético) | Arquivos gerados, registro, códigos de saída | `tests/integration/test_treinar.py`, `tests/integration/test_avaliar_teste.py` | `uv run pytest -m integration -q` |
| Notebook de resultados | none | — | `notebooks/03_resultados.ipynb` | `uv run jupyter nbconvert --to notebook --execute <nb> --output <nb>` |

## Parallelism Assessment

| Test Type | Parallel-Safe? | Isolation Model | Evidence |
| --------- | -------------- | --------------- | -------- |
| unit | Yes | Funções puras, `tmp_path` | Padrão das features 01–02 |
| integration | No | Um PostgreSQL compartilhado; `models/` e `reports/` em `tmp_path` via `PROJETO_A_MODELS_DIR` e `PROJETO_A_REPORTS_DIR` | conftest da feature 01 |

## Gate Check Commands

| Gate Level | When to Use | Command |
| ---------- | ----------- | ------- |
| Quick | Tasks só com testes unitários | `uv run pytest -m "not integration" -q` |
| Full | Tasks com integração (exige `DATABASE_URL`) | `uv run pytest -q` |
| Build | Fim de fase | `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` |

---

## Execution Plan

Pré-requisito: feature 02 concluída (`base_modelo`, `auditoria_cortes`, `ler_base`, `checar_colunas`).

### Phase 1: Funções puras (Parallel OK — arquivos diferentes)

```
┌→ T1 [P] → T2 → T3      (avaliacao.py)
└→ T4 [P] → T5           (modelos.py)
```

### Phase 2: Treino (Sequential)

```
T3, T5 → T6 → T7 → T8
```

### Phase 3: Teste único (Sequential)

```
T8 → T9 → T10 → T11
```

### Phase 4: Dados reais (Sequential)

```
T11 → T12
```

---

## Task Breakdown

### T1: Ordenação, captura e calibração [P]

**What**: `ordenar`, `capture_at_k`, `calibration_table` e `needs_recalibration`.
**Where**: `src/projeto_a/avaliacao.py`, `tests/unit/test_avaliacao.py`
**Depends on**: None (feature 02 concluída)
**Reuses**: interfaces do projeto-a-reclamacoes
**Requirement**: AVA-05, AVA-07, AVA-08

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Exemplo do AVA-05: n 2, captura 0,6667, precisão 1,0, lift 3,3333 e teto 0,6667
- [x] Empate na fronteira resolvido pelo bucket crescente; `k = 1,0` com N = 7 contata 7
- [x] 1.000 linhas dão 10 bins de 100; 1.005 linhas dão bins de 100 ou 101
- [x] Probabilidades iguais à taxa de cada bin: `needs_recalibration` falso; um bin com diferença 0,06: verdadeiro
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: anteriores + 6 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(avaliacao): add top-k capture and decile calibration`

---

### T2: Bootstrap pareado

**What**: `paired_bootstrap`, `resumir` e `diferencas`.
**Where**: `src/projeto_a/avaliacao.py` (modify), `tests/unit/test_avaliacao_bootstrap.py`
**Depends on**: T1
**Reuses**: interface do projeto-a-reclamacoes
**Requirement**: AVA-02, AVA-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Dois modelos com o mesmo escore: diferença 0 e IC [0; 0] nas três métricas
- [x] Escore perfeito contra escore aleatório: IC da diferença de PR-AUC acima de zero e `ic_exclui_zero` verdadeiro
- [x] Amostra com 1 positivo em 50: reamostragens sem positivo contadas fora de `n_boot_validos`
- [x] Mesma semente: resultado idêntico; semente diferente: resultado diferente
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: anteriores + 4 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(avaliacao): add paired bootstrap with percentile intervals`

---

### T3: Auditoria por grupo

**What**: `group_audit`.
**Where**: `src/projeto_a/avaliacao.py` (modify), `tests/unit/test_avaliacao_auditoria.py`
**Depends on**: T2
**Reuses**: interface do projeto-a-reclamacoes
**Requirement**: AUD-02

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Grupo com n = 99: só nome e `suprimido = verdadeiro`
- [x] Grupo com n = 200 e 15 positivos: n e positivos preenchidos, métricas vazias
- [x] Grupo cujo escore é ruído: `relevante` verdadeiro; grupo igual ao global: falso
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: anteriores + 3 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(avaliacao): add group audit with small-cell suppression`

---

### T4: Categorias raras e recência [P]

**What**: `RareGrouper` por código distinto e `Recencia`. Reutilizar `config.MODELS_DIR` da feature 01.
**Where**: `src/projeto_a/modelos.py`, `tests/unit/test_modelos.py`
**Depends on**: None (feature 02 concluída)
**Reuses**: padrão de `PROJETO_A_*_DIR` da feature 01
**Requirement**: MOD-01

**Tools**:
- MCP: Context7 (scikit-learn: API de estimador próprio)
- Skill: NONE

**Done when**:
- [x] `PROJETO_A_MODELS_DIR` muda `MODELS_DIR`
- [x] `RareGrouper` com 300 profissões retém até 250 por frequência de códigos distintos e nome. Vazio vira `ignorada`, inédita vira `outras`. Tipo fixo com até 252 categorias no treino e na previsão
- [x] Uma profissão com 34 códigos repetidos nos três cortes (102 linhas) e outra com 99 códigos viram `outras`. Com 100 distintos uma categoria dentro das 250 permanece. Repetir para UF e conferir que nenhum identificador fica salvo
- [x] `Recencia`: probabilidade não decrescente nos dias; `decision_function` devolve os dias; tem `classes_`
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Passam os testes de categorias, contagem distinta, diretório e recência

**Tests**: unit
**Gate**: quick
**Commit**: `feat(modelos): add rare category grouping and recency baseline`

---

### T5: Pipelines e regra de escolha

**What**: `signed_log1p`, `build_logreg`, `build_hgb`, `CANDIDATOS`, `selecionar`, `ranking` e `impressao(contexto)`.
**Where**: `src/projeto_a/modelos.py` (modify), `tests/unit/test_modelos.py` (modify)
**Depends on**: T4
**Reuses**: interfaces do projeto-a-reclamacoes
**Requirement**: MOD-01, MOD-03

**Tools**:
- MCP: Context7 (scikit-learn: `ColumnTransformer`, `TargetEncoder`)
- Skill: NONE

**Done when**:
- [x] Os dois pipelines recebem `raras__codigos` alinhados ao treino e preveem em [0, 1] sem códigos na previsão. Testar `dias_desde_adesao` e UF vazios e profissão nova
- [x] `signed_log1p([-2, -1, 0, 1, 2])` dá `[-log(3), -log(2), 0, log(2), log(3)]`; NaN original é preservado. A logística completa ajusta e prevê com esses valores nas cinco colunas monetárias, sem gerar infinito ou imputar negativos como ausentes
- [x] O boosting ajusta com 300 profissões (graças ao `RareGrouper`)
- [x] Para cada combinação de `learning_rate` ∈ {0,05; 0,1} e `max_leaf_nodes` ∈ {15; 31}, `get_params` do estimador confirma exatamente os valores recebidos; são quatro pares distintos
- [x] `selecionar`: logística 0,398 e boosting 0,400 → logística; logística 0,390 e boosting 0,400 → boosting; diferença de exatamente 0,005 → boosting
- [x] Com PR-AUC de 0,398 para recência, 0,400 para logística e 0,402 para o melhor boosting, escolher recência e marcar logística como concorrente pela mesma tolerância. Verificar também vitórias de logística e boosting
- [x] `impressao` é estável para o mesmo contexto em ordem diferente de chaves; muda ao alterar o sha256 de um recurso só do teste, pct/sal, um corte/m, FEATURES em ordem, versão do pipeline ou parâmetros/semente/calibrador de qualquer um dos três modelos, inclusive um não escolhido
- [x] Conferir os três hashes de AD-010. Documentação, CLI, figuras, configuração de pytest e LF/CRLF não alteram a identidade. Alterar código de cálculo, dependências ou parâmetros efetivos muda a impressão. Métricas numéricas são comparadas separadamente na T9
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: cobrir cada caso acima, parametrizando valores monetários, quatro configurações e campos da identidade

**Tests**: unit
**Gate**: quick
**Commit**: `feat(modelos): add logistic and boosting pipelines with selection rule`

---

### T6: Treino e escolha na validação

**What**: `treino.treinar` com a tabela de validação e a recalibração.
**Where**: `src/projeto_a/treino.py`, `tests/unit/test_treino.py`
**Depends on**: T3, T5
**Reuses**: `modelos`, `avaliacao`
**Requirement**: MOD-01, MOD-02, MOD-03, MOD-04, MOD-06

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] A base sintética com sinal na recência e num valor gera 6 linhas, um `escolhido`, um `concorrente` diferente da recência e logística ou boosting acima da recência. Conferir n, taxa base, cortes, PR-AUC, ROC-AUC, Brier e captura a 10% antes da recalibração
- [x] Espionar os ajustes dos seis candidatos e dos transformadores. Somente linhas de treino chegam a `fit` e `fit_transform`. Apenas `RareGrouper` recebe os códigos como metadados, fora de `X`
- [x] Alterar somente os alvos da validação preserva os seis modelos-base e suas previsões em um X fixo, com a mesma semente; escolha e calibrador podem mudar. Mutação manual que concatena treino e validação antes de ajustar deve fazer o teste falhar, e é desfeita antes do commit
- [x] Com `needs_recalibration` forçado a verdadeiro: calibrador sigmoide ajustado na validação e `recalibrado` verdadeiro
- [x] `FEATURES` trocada para incluir `genero` (monkeypatch): `LeakageError` antes de qualquer ajuste
- [x] Duas execuções: tabelas de validação e previsões dos modelos-base idênticas; a impressão, que depende da proveniência do banco, é conferida na T8
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: cobrir separadamente os ajustes dos candidatos, transformadores e calibrador, além da mutação dos alvos

**Tests**: unit
**Gate**: quick
**Commit**: `feat(treino): train candidates and select on validation cut`

---

### T7: Estabilidade em janela crescente

**What**: `treino.estabilidade`.
**Where**: `src/projeto_a/treino.py` (modify), `tests/unit/test_treino.py` (modify)
**Depends on**: T6
**Reuses**: `avaliacao.capture_at_k`
**Requirement**: EST-01

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Linhas para todos os cortes até a validação. Primeiro treino só recência sem Brier. Demais com escolhido e recência sem duplicar `(corte, modelo)`. Testar recência vencedora e os dois calendários
- [x] No calendário padrão, `cortes_de_treino` de 2025-05-31 lista só 2024-05-31 e 2024-11-30; no recuado, as três datas vêm dos respectivos cortes de `CORTES`
- [x] Conferir em cada ajuste de janela que as categorias aprendidas usam apenas códigos dos treinos anteriores
- [x] Base com o sinal invertido no terceiro corte de treino: a queda de PR-AUC aparece nesse corte, identificado pelo calendário
- [x] Gate check passes: `uv run pytest -m "not integration" -q`
- [x] Test count: anteriores + 3 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(treino): add expanding-window stability by cut`

---

### T8: Comando `treinar`

**What**: `rodar_treino`, o comando `treinar` e o cenário volumoso do gerador sintético.
**Where**: `src/projeto_a/treino.py` (modify), `src/projeto_a/__main__.py` (modify), `tests/fixtures/sintetico.py` (modify), `tests/integration/test_treinar.py`
**Depends on**: T7
**Reuses**: `variaveis.ler_base`
**Requirement**: MOD-05, MOD-06

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Cenário volumoso: 3.000 investidores sintéticos, todos com código dentro da amostra de 10% (`na_amostra(codigo, 10)`), de 2023-01 a 2026-11, com abandono ligado à recência e pelo menos 2 famílias de primeiro título com 100 ou mais investidores com adesão a partir de 2023 (coorte do Kaplan-Meier); passa por `carregar` e `variaveis`
- [x] `treinar` grava modelos e `manifest_modelos.json` em `PROJETO_A_MODELS_DIR`, `validacao.csv` com a impressão da avaliação e `estabilidade.csv`; contexto vem dos metadados da base e contém os três modelos
- [x] Alterar só o manifesto bruto não muda a proveniência dos modelos. Ausência de metadados ou calendário incompatível impede o treino antes do ajuste
- [x] Mudar SQL de tipagem após a carga exige `carregar`. Mudar `sql/120_*.sql` após a construção exige `variaveis` mesmo com as mesmas colunas. Após reconstrução os hashes efetivos mudam. Alterar só README não exige reconstrução
- [x] Duas execuções dão `validacao.csv` idêntico; sem `base_modelo`, código 1 com a instrução
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- [x] Test count: cobrir artefatos, proveniência efetiva, repetição e recusa de base/metadados inválidos

**Tests**: integration
**Gate**: build
**Commit**: `feat(cli): wire treinar command`

---

### T9: Registro e métricas do teste

**What**: `verificar_registro`, `concluir_registro`, `rodar_avaliacao` (pontuação, `metricas_teste.csv`, `diferencas_teste.csv`) e o comando `avaliar-teste`.
**Where**: `src/projeto_a/avaliacao_teste.py`, `src/projeto_a/__main__.py` (modify), `tests/unit/test_registro.py`, `tests/integration/test_avaliar_teste.py`
**Depends on**: T8
**Reuses**: `avaliacao.paired_bootstrap`, `resumir`, `diferencas`
**Requirement**: AVA-01, AVA-02, AVA-03, AVA-04

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Sem registro, criar entrada durável antes de ler o teste. Mesmo contexto repete sem mudar a entrada completa. Outro contexto falha antes da leitura. `--nova-avaliacao` acrescenta entrada mesmo se o contexto for igual. As três versões são conferidas mesmo com essa opção
- [x] Revisão só nas operações do teste, seguida de carga/variáveis/treino, mantém escolhido e métricas de validação mas muda a identidade e bloqueia a repetição sem `--nova-avaliacao`
- [x] Alterar somente um modelo de comparação muda a identidade e exige nova entrada; base diferente da usada pelos modelos pede `treinar`, inclusive quando `--nova-avaliacao` foi passado
- [x] Mesma identidade: perturbações de até 1e-4 nas métricas de validação e de teste preservam o registro; diferença maior, chaves/contagens distintas ou ausência em outra posição gera `DivergenciaReproducao` sem sobrescrever os relatórios anteriores. Divergência na validação é detectada antes de ler o teste
- [x] Falha simulada depois da pontuação: a entrada existe com `sha256_metricas` vazio e a nova execução a completa
- [x] No modo adiado, a entrada persistente fica incompleta mesmo com métricas temporárias válidas. A conclusão explícita confere a impressão, preenche a entrada uma vez e preserva os bytes nas repetições
- [x] `metricas_teste.csv` e `diferencas_teste.csv` têm 9 linhas cada. Testar as três vitórias. Por métrica, pares logística − recência, boosting de referência − recência e boosting de referência − logística. Somente concorrente − recência marcado como principal. Nenhuma autocomparação
- [x] Com a base ainda antiga, trocar um SQL de carga ou de variáveis e confirmar a recusa antes de ler o teste. Trocar apenas a versão de modelagem exige `treinar`
- [x] Duas execuções com o mesmo modelo: CSVs idênticos
- [x] Gate check passes: `uv run pytest -q`
- [x] Test count: cobrir cada transição, alterações isoladas de dados/modelos, limites da tolerância e retomada após falha

**Tests**: unit + integration
**Gate**: full
**Commit**: `feat(avaliacao): add single-use test evaluation with paired bootstrap`

---

### T10: Captura, calibração e linha do teste na estabilidade

**What**: `captura.csv`, `calibracao.csv`, estabilidade sem duplicatas e conclusão da população de teste a partir da avaliação registrada.
**Where**: `src/projeto_a/avaliacao_teste.py` (modify), `tests/integration/test_avaliar_teste.py` (modify)
**Depends on**: T9
**Reuses**: `capture_at_k`, `calibration_table`
**Requirement**: AVA-01, AVA-06, AVA-07, AVA-08, MOD-04, EST-02

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `captura.csv` com 3 modelos × 4 valores de k e as colunas do design
- [x] `calibracao.csv` com 10 bins por modelo, mais a linha `todos` com o Brier igual ao de `metricas_teste.csv`
- [x] Com 999 investidores o decil de 99 fica suprimido sem taxas e os de 100 permanecem publicados. Confirmar que a supressão na exportação não modifica o cálculo interno
- [x] `estabilidade.csv` ganha uma linha do teste por modelo distinto entre escolhido e recência. Verificar os números contra `metricas_teste.csv` e a unicidade das chaves após repetição
- [x] Com máximo de 0,04 na validação e 0,08 no teste, publicar o desvio de 0,08 sem chamar ajuste. Verificar também o limite de 0,05 e a decisão positiva só na validação
- [x] `populacao_cortes.csv` passa de `pendente` para `avaliado` apenas no sucesso. Conferir população e sem cadastro com 99 e 100 investidores, sem alterar outros cortes. Recusa, interrupção e divergência de métricas preservam o CSV anterior
- [x] Gate check passes: `uv run pytest -q`
- [x] Passam os testes de captura, calibração, publicação dos agregados e repetição da estabilidade

**Tests**: integration
**Gate**: full
**Commit**: `feat(avaliacao): write capture, calibration and test stability tables`

---

### T11: Auditoria e importância

**What**: `auditoria.csv` (junção com `auditoria_cortes` depois da pontuação) e `importancia.csv`.
**Where**: `src/projeto_a/avaliacao_teste.py` (modify), `tests/integration/test_avaliar_teste.py` (modify)
**Depends on**: T10
**Reuses**: `group_audit`, `permutation_importance`
**Requirement**: AUD-01, AUD-02, AUD-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `auditoria.csv` com gênero, faixas etárias e regiões; grupo sintético pequeno suprimido
- [x] Nenhuma coluna de `auditoria_cortes` chega ao modelo (o teste espiona a entrada do `predict_proba`)
- [x] `importancia.csv` com as 21 variáveis em ordem decrescente; com mais de 50.000 linhas, usa 50.000
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
- [x] Test count: anteriores + 3 novos pass

**Tests**: integration
**Gate**: build
**Commit**: `feat(avaliacao): add group audit and permutation importance outputs`

---

### T12: Execução real e notebook de resultados

**What**: `treinar` e `avaliar-teste` nos dados reais, uma vez, e o notebook que lê os CSVs.
**Where**: `reports/*.csv` desta feature, `reports/populacao_cortes.csv`, `reports/teste_registro.json`, `notebooks/03_resultados.ipynb`, `.specs/STATE.md` (Handoff)
**Depends on**: T11
**Reuses**: —
**Requirement**: AVA-01, AVA-03, AVA-06, EST-01, AUD-02 (com dados reais)

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `treinar` roda uma vez. Registrar no Handoff os ids de escolhido e concorrente e a decisão de recalibração antes de consultar o teste
- [x] `avaliar-teste` roda uma vez. Conferir registro completo, taxas permitidas de população e desvios observados para o README
- [x] O notebook roda do início ao fim lendo só `reports/*.csv`
- [x] Nenhum ajuste de modelo depois de ver o teste; se for indispensável, `--nova-avaliacao` e registro no Handoff para o README

**Tests**: none
**Gate**: build
**Commit**: `chore(reports): add model selection and single test evaluation results`

---

## Parallel Execution Map

```
Phase 1 (Parallel):
  ├── T1 [P] ──→ T2 ──→ T3
  └── T4 [P] ──→ T5

Phase 2 (Sequential):
  T3, T5 complete, then:
    T6 ──→ T7 ──→ T8

Phase 3 (Sequential):
  T8 ──→ T9 ──→ T10 ──→ T11

Phase 4 (Sequential):
  T11 ──→ T12
```

---

## Task Granularity Check

| Task | Scope | Status |
| ---- | ----- | ------ |
| T1: captura e calibração | 4 funções pequenas | ⚠️ OK (coesas) |
| T2: bootstrap | 3 funções do mesmo fluxo | ⚠️ OK (coesas) |
| T3: auditoria | 1 função | ✅ Granular |
| T4: raras e recência | 2 classes | ⚠️ OK (coesas) |
| T5: pipelines e escolha | 2 construtores + regra | ⚠️ OK (coesos) |
| T6: treinar | 1 função | ✅ Granular |
| T7: estabilidade | 1 função | ✅ Granular |
| T8: comando treinar | casca + CLI + cenário de teste | ⚠️ OK (pré-requisito dos testes de integração) |
| T9: registro e métricas | 1 módulo novo + comando | ⚠️ OK (uma pontuação) |
| T10: captura e calibração do teste | Relatórios da mesma avaliação | ⚠️ OK (mesma pontuação) |
| T11: auditoria e importância | 2 saídas | ✅ Granular |
| T12: dados reais | Execução + notebook | ✅ Granular |

## Diagram-Definition Cross-Check

| Task | Depends On (task body) | Diagram Shows | Status |
| ---- | ---------------------- | ------------- | ------ |
| T1 | None | início do ramo `avaliacao.py` | ✅ Match |
| T2 | T1 | T1 → T2 | ✅ Match |
| T3 | T2 | T2 → T3 | ✅ Match |
| T4 | None | início do ramo `modelos.py` | ✅ Match |
| T5 | T4 | T4 → T5 | ✅ Match |
| T6 | T3, T5 | T3, T5 → T6 | ✅ Match |
| T7 | T6 | T6 → T7 | ✅ Match |
| T8 | T7 | T7 → T8 | ✅ Match |
| T9 | T8 | T8 → T9 | ✅ Match |
| T10 | T9 | T9 → T10 | ✅ Match |
| T11 | T10 | T10 → T11 | ✅ Match |
| T12 | T11 | T11 → T12 | ✅ Match |

T1 e T4 não compartilham arquivos nem dependem um do outro: `[P]` válido. T2 e T3 ficam em sequência porque mexem no mesmo `avaliacao.py`.

## Test Co-location Validation

| Task | Code Layer Created/Modified | Matrix Requires | Task Says | Status |
| ---- | --------------------------- | --------------- | --------- | ------ |
| T1 | Métricas | unit | unit | ✅ OK |
| T2 | Métricas | unit | unit | ✅ OK |
| T3 | Auditoria | unit | unit | ✅ OK |
| T4 | Modelos | unit | unit | ✅ OK |
| T5 | Modelos | unit | unit | ✅ OK |
| T6 | Treino | unit | unit | ✅ OK |
| T7 | Treino | unit | unit | ✅ OK |
| T8 | Casca com banco + CLI | integration | integration | ✅ OK |
| T9 | Registro (puro) + casca + CLI | unit + integration | unit + integration | ✅ OK |
| T10 | Casca com banco | integration | integration | ✅ OK |
| T11 | Casca com banco | integration | integration | ✅ OK |
| T12 | Notebook + execução | none | none | ✅ OK |

## Tools per task (to confirm before Execute)

MCPs disponíveis: Context7. Skills: `tlc-spec-driven`, `ponytail`. Uso por task no campo **Tools**; confirmar antes do Execute.
