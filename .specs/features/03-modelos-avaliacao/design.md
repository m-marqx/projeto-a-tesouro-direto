# 03 — Modelos e avaliação — Design

**Spec**: `.specs/features/03-modelos-avaliacao/spec.md`
**Status**: Draft

---

## Architecture Overview

`treinar` lê `base_modelo` (papéis `treino` e `validacao`), ajusta os candidatos só nos cortes de treino, compara na validação, decide a recalibração e grava os modelos. `avaliar-teste` confere o registro, pontua o corte de teste uma única vez, e todas as tabelas do teste saem dessa pontuação. A lógica fica em funções puras sobre DataFrames e arrays, testáveis sem banco; o banco só entra na leitura.

```mermaid
graph TD
    B[(base_modelo<br/>treino + validação)] --> L[variaveis.ler_base<br/>+ checar_colunas]
    L --> M[modelos: Recencia, build_logreg,<br/>build_hgb x4]
    M -->|fit nos cortes de treino| V[treino.treinar:<br/>métricas na validação]
    V --> S[modelos.selecionar]
    S --> C{needs_recalibration?}
    C -->|sim| K[CalibratedClassifierCV<br/>FrozenEstimator, sigmoid]
    C -->|não| P[models/*.joblib<br/>+ impressão digital]
    K --> P
    V --> CSV1[reports/validacao.csv]
    M --> W[treino.estabilidade:<br/>janela crescente] --> CSV2[reports/estabilidade.csv]
    P --> R{teste_registro.json}
    T[(base_modelo<br/>teste)] --> Q
    R -->|impressão nova ou igual| Q[pontuação única do teste]
    Q --> BS[paired_bootstrap] --> CSV3[metricas_teste.csv<br/>diferencas_teste.csv]
    Q --> CP[capture_at_k<br/>calibration_table] --> CSV4[captura.csv<br/>calibracao.csv]
    A[(auditoria_cortes)] --> AU
    Q --> AU[group_audit] --> CSV5[auditoria.csv]
    Q --> PI[permutation_importance] --> CSV6[importancia.csv]
    Q --> CSV2
```

---

## Code Reuse Analysis

### Existing Components to Leverage

| Component | Location | How to Use |
| --------- | -------- | ---------- |
| `ler_base`, `FEATURES`, `CATEGORICAS`, `checar_colunas`, `LeakageError` | `src/projeto_a/variaveis.py` (feature 02) | Única porta de entrada dos modelos; `checar_colunas` antes de treinar e de pontuar |
| `CORTES` | `src/projeto_a/cortes.py` (feature 02) | Ordem dos cortes na estabilidade |
| `bucket` | `src/projeto_a/amostra.py` (feature 01) | Desempate na captura e na seleção do top 20% |
| `SEED`, `REPORTS_DIR` | `src/projeto_a/config.py` (feature 01) | Sementes e caminhos; `MODELS_DIR` é novo, com `PROJETO_A_MODELS_DIR` |
| Gerador sintético | `tests/fixtures/sintetico.py` | Ganha um cenário volumoso com sinal plantado (T8) |
| `paired_bootstrap`, `capture_at_k`, `calibration_table`, `needs_recalibration`, `group_audit`, `build_logreg`, `build_hgb`, `RareGrouper` | Design do projeto-a-reclamacoes (AD-009) | Mesmos nomes e saídas, reescritos aqui |

### Integration Points

| System | Integration Method |
| ------ | ------------------ |
| scikit-learn 1.10 | Conferido rodando: `categorical_features="from_dtype"` (padrão), `ValueError` acima de 255 categorias, `TargetEncoder` (`shuffle` e `random_state` obsoletos), `CalibratedClassifierCV(FrozenEstimator(m), method="sigmoid")`, `IsotonicRegression(out_of_bounds="clip")`, `permutation_importance(scoring="average_precision")` |
| joblib | Vem com o scikit-learn; salva os modelos em `models/` |
| git | `git rev-parse HEAD` para o registro do teste; sem git, grava `desconhecido` |

---

## Components

### modelos

- **Purpose**: Candidatos com a mesma interface e a regra de escolha.
- **Location**: `src/projeto_a/modelos.py`
- **Interfaces**:
  - `RareGrouper(colunas: Sequence[str], min_count: int = 100, max_categories: int = 250)`: transformador do scikit-learn. `fit` aprende, por coluna, as categorias com pelo menos `min_count` linhas, no máximo `max_categories`, ordenadas por frequência e depois por nome. `transform` devolve uma cópia do DataFrame com essas colunas num `CategoricalDtype` fixo: vazio vira `ignorada` e o resto vira `outras`
  - `Recencia`: classificador do scikit-learn (`classes_`, `predict_proba`, `decision_function`). `fit` ajusta `IsotonicRegression(increasing=True, out_of_bounds="clip")` do alvo sobre `dias_desde_ultima_compra`; `decision_function` devolve os dias brutos
  - `build_logreg(seed: int) -> Pipeline`: `RareGrouper` → `ColumnTransformer` → `LogisticRegression(max_iter=1000, random_state=seed)`. O `ColumnTransformer` trata contagens, valores e dias com `FunctionTransformer(np.log1p)`, depois `SimpleImputer(strategy="median", add_indicator=True)`, depois `StandardScaler`. As frações vão só para o `StandardScaler`. `uf` passa por `OneHotEncoder(handle_unknown="ignore")` e `profissao` por `TargetEncoder()`
  - `build_hgb(learning_rate: float, max_leaf_nodes: int, seed: int) -> Pipeline`: `RareGrouper` → `HistGradientBoostingClassifier(categorical_features="from_dtype", max_iter=300, early_stopping=True, random_state=seed)`
  - `CANDIDATOS: tuple[str, ...]`, do mais simples ao mais complexo: `recencia`, `logistica`, `hgb_15_0.05`, `hgb_15_0.1`, `hgb_31_0.05`, `hgb_31_0.1`
  - `selecionar(pr_auc: Mapping[str, float], tol: float = 0.005) -> str`: o primeiro de `CANDIDATOS` presente no mapa com PR-AUC > máximo − `tol`. O "boosting de referência" do teste é `selecionar` restrito aos `hgb_*`
  - `ranking(modelo, X) -> np.ndarray`: `decision_function` na recência, `predict_proba(X)[:, 1]` nos demais
  - `impressao(modelo: str, params: Mapping[str, object], recalibrado: bool, metricas_validacao: Mapping[str, float]) -> str`: sha256 do JSON canônico (`sort_keys=True`), com as métricas arredondadas a 4 casas
- **Dependencies**: scikit-learn, numpy, pandas
- **Reuses**: `build_logreg`, `build_hgb`, `RareGrouper` (interfaces do projeto-a-reclamacoes)

### avaliacao

- **Purpose**: Métricas, bootstrap, captura, calibração e auditoria, como funções puras.
- **Location**: `src/projeto_a/avaliacao.py`
- **Interfaces**:
  - `METRICAS`: `pr_auc` = `average_precision_score` e `roc_auc` = `roc_auc_score` sobre o `ranking`; `brier` = `brier_score_loss` sobre a probabilidade
  - `paired_bootstrap(y, ranking: Mapping[str, np.ndarray], prob: Mapping[str, np.ndarray], n_boot: int = 1000, seed: int = 42) -> pd.DataFrame`: uma linha por (reamostragem, modelo, métrica). Cada reamostragem sorteia índices com `np.random.default_rng(seed)` e usa os mesmos índices em todos os modelos; uma reamostragem com uma só classe dá `NaN` nas métricas de ordenação
  - `resumir(boot, pontual) -> pd.DataFrame`: valor na amostra completa, percentis 2,5 e 97,5 e `n_boot_validos`
  - `diferencas(boot, pontual, pares: Sequence[tuple[str, str]]) -> pd.DataFrame`: a diferença pareada em cada reamostragem, com IC e `ic_exclui_zero`
  - `ordenar(ranking, desempate) -> np.ndarray`: `np.lexsort((desempate, -ranking))`
  - `capture_at_k(y, ranking, desempate, ks=(0.05, 0.10, 0.20, 0.30)) -> pd.DataFrame`: contata `min(N, ceil(k × N))`
  - `calibration_table(y, prob, n_bins: int = 10) -> pd.DataFrame`: ordenação estável pela probabilidade e `np.array_split` em `n_bins` partes
  - `needs_recalibration(tabela, tol: float = 0.05) -> bool`
  - `group_audit(y, prob, selecionado, grupos: pd.DataFrame, min_n=100, min_pos=20, tol=0.05) -> pd.DataFrame`: uma linha por (dimensão, grupo)
- **Dependencies**: scikit-learn (métricas), numpy, pandas
- **Reuses**: interfaces do projeto-a-reclamacoes (AD-009)

### treino

- **Purpose**: Comando `treinar` (MOD-01 a MOD-06, EST-01).
- **Location**: `src/projeto_a/treino.py`
- **Interfaces**:
  - `treinar(base: pd.DataFrame, seed: int = 42) -> ResultadoTreino`: puro. Ajusta os 6 candidatos nas linhas `treino`, mede na `validacao`, escolhe, recalibra se preciso e devolve os modelos, a tabela de validação e a impressão
  - `estabilidade(base: pd.DataFrame, escolhido: str, seed: int = 42) -> pd.DataFrame`: para cada corte i depois do primeiro, até a validação, treina a configuração escolhida nos cortes de treino anteriores a i e pontua i. O Brier usa a probabilidade sem calibrador (coluna `calibrado = false`)
  - `rodar_treino(conn, models_dir: Path, reports_dir: Path) -> list[Path]`: `ler_base(["treino", "validacao"])`, `treinar`, `estabilidade` e gravação. Os modelos vão para arquivos temporários renomeados no fim
- **Dependencies**: `modelos`, `avaliacao`, `variaveis`, joblib
- **Reuses**: —

### avaliacao_teste

- **Purpose**: Comando `avaliar-teste` (AVA-01 a AVA-08, EST-02, AUD-01 a AUD-03).
- **Location**: `src/projeto_a/avaliacao_teste.py`
- **Interfaces**:
  - `verificar_registro(registro: list[dict], impressao: str, nova: bool) -> str`: devolve `primeira`, `repetida` ou `nova`; levanta `TesteJaAvaliado` se a impressão difere e `nova` é falso
  - `rodar_avaliacao(conn, models_dir: Path, reports_dir: Path, nova_avaliacao: bool = False) -> list[Path]`. Ordem fixa:
    1. Ler os modelos e a impressão de `validacao.csv` e verificar o registro.
    2. Gravar a entrada (`sha256_metricas` vazio) antes de ler o teste.
    3. Ler o teste, rodar `checar_colunas` e pontuar uma vez (ranking e probabilidade por modelo).
    4. Gerar as tabelas do teste: bootstrap, captura, calibração, a linha do teste em `estabilidade.csv`, auditoria e importância.
    5. Completar a entrada com o sha256 de `metricas_teste.csv`.
  - A auditoria lê `auditoria_cortes` do corte de teste numa consulta separada e junta por código depois da pontuação. O top 20% é o do modelo escolhido, na ordem de `ordenar`
  - A importância usa no máximo 50.000 linhas sorteadas com a semente 42 e o pipeline escolhido sem calibrador (a sigmoide não muda a ordem, então o AP é o mesmo)
- **Dependencies**: `modelos`, `avaliacao`, `variaveis`, `amostra`, `subprocess` (git)
- **Reuses**: —

### CLI

- `treinar`; `avaliar-teste [--nova-avaliacao]`. Código 1 para `LeakageError`, `TesteJaAvaliado`, `base_modelo` vazia e modelos ausentes, sempre com a instrução do próximo passo.

---

## Data Models

Todos os CSVs usam `float_format="%.6f"` e ordem fixa de linhas, para que duas execuções deem o mesmo texto.

| Arquivo | Colunas |
| ------- | ------- |
| `validacao.csv` | `modelo, pr_auc, roc_auc, brier, escolhido, recalibrado, impressao` (impressão só na linha escolhida) |
| `estabilidade.csv` | `corte, papel, modelo, cortes_de_treino, n, taxa_base, pr_auc, roc_auc, brier, captura_10, calibrado` |
| `metricas_teste.csv` | `modelo, metrica, valor, ic_inf, ic_sup, n_boot_validos` |
| `diferencas_teste.csv` | `par, metrica, diferenca, ic_inf, ic_sup, ic_exclui_zero, n_boot_validos` |
| `captura.csv` | `modelo, k, n_contatados, positivos_capturados, captura, precisao, lift, teto` |
| `calibracao.csv` | `modelo, bin, n, prob_media, taxa_observada, diferenca, brier` (linha `bin = todos` por modelo, a única com `brier`) |
| `importancia.csv` | `variavel, queda_media, queda_desvio` |
| `auditoria.csv` | `dimensao, grupo, suprimido, n, positivos, taxa_base, prob_media, diferenca, pr_auc, recall_top20, taxa_selecao_top20, relevante` |

`teste_registro.json`: lista de entradas `{data, commit, modelo, impressao, sha256_metricas}`.

---

## Error Handling Strategy

| Error Scenario | Handling | User Impact |
| -------------- | -------- | ----------- |
| `base_modelo` vazia ou sem um papel | `ErroDados("rode variaveis antes")` | Código 1 com a instrução |
| `models/` ou `validacao.csv` ausente | Para antes de ler o teste | Código 1 pedindo `treinar` |
| Registro com outra impressão | `TesteJaAvaliado`, sem ler o teste | Código 1 explicando `--nova-avaliacao` |
| Falha no meio de `treinar` | Arquivos temporários descartados | `models/` anterior intacto |
| Falha no meio de `avaliar-teste` | A entrada fica com `sha256_metricas` vazio | Rodar de novo com o mesmo modelo completa a entrada |
| Reamostragem com uma só classe | `NaN` e contagem em `n_boot_validos` | IC calculado com as válidas |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| ------- | -------------------- | ------ | ---------- |
| Profissão com mais de 255 valores | `modelos.RareGrouper` | O boosting falha com `ValueError` (conferido) | Agrupamento aprendido no treino, máximo de 250 categorias |
| Bytes do modelo e previsões exatas variam entre máquinas | `modelos.impressao` | Registro bloquearia uma reprodução legítima | Impressão pela configuração e pelas métricas da validação a 4 casas; se ainda assim mudar, a mensagem explica e `--nova-avaliacao` registra a entrada |
| Bootstrap lento: 1.000 × 3 modelos × 2 métricas de ordenação | `avaliacao.paired_bootstrap` | Pode estourar 1 hora (RNF02) | Tempo registrado em `tempos.csv` (feature 04); se estourar, limitar linhas por reamostragem como o `max_rows` do projeto-a-reclamacoes, com nota no README |
| Calibrador ajustado na validação deixa o Brier da validação otimista | `treino.treinar` | Leitura errada da validação | A validação só decide; o Brier reportado é o do teste |
| Empates na recência | `avaliacao.ordenar` | Captura dependeria da ordem das linhas | Desempate pelo bucket do código |
| Modelo não supera a recência | — | Resultado fraco | Resultado válido pelo PRD; o README explica e destaca calibração e captura |
| Teste usado mais de uma vez | `avaliacao_teste` | Métrica otimista | Registro gravado antes de ler o teste; outra impressão só com `--nova-avaliacao`, citado no README |
| Colunas da auditoria entrarem no modelo | `avaliacao_teste` | Vazamento e uso de atributo sensível | Junção só depois da pontuação; `checar_colunas` antes de treinar e de pontuar |

---

## Tech Decisions (only non-obvious ones)

| Decision | Choice | Rationale |
| -------- | ------ | --------- |
| Recência com dois sinais | Dias brutos para ordenar; isotônica para a probabilidade | A isotônica cria empates que mudariam PR-AUC e captura |
| `decision_function` na `Recencia` | Devolve os dias | O avaliador de AP do scikit-learn e o `FrozenEstimator` usam esse método; a importância e a calibração ficam coerentes com a ordenação |
| Só o modelo escolhido recebe calibrador | Os outros entram crus no teste | A recalibração é decisão sobre o modelo escolhido |
| Funções puras + casca de banco | `treinar(base)` e `rodar_treino(conn, ...)` | A maior parte dos testes roda sem PostgreSQL |
| Registro gravado antes da pontuação | Entrada com `sha256_metricas` vazio | Uma falha não abre brecha para avaliar outro modelo sem registro |
