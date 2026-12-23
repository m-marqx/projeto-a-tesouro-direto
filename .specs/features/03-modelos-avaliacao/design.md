# 03 — Modelos e avaliação — Design

**Spec**: `.specs/features/03-modelos-avaliacao/spec.md`
**Status**: Implemented (2026-12-23)

---

## Architecture Overview

`treinar` valida a proveniência da base, ajusta os candidatos em treino e usa a validação para definir escolhido, concorrente e recalibração. `avaliar-teste` valida a cadeia, registra a execução antes de ler o teste e usa uma única pontuação para os relatórios. A análise de importância por permutação é descritiva.

```mermaid
graph TD
    B[(base_modelo<br/>treino + validação)] --> L[variaveis.ler_base<br/>+ checar_colunas]
    L --> M[modelos: Recencia, build_logreg,<br/>build_hgb x4]
    M -->|fit nos cortes de treino| V[treino.treinar:<br/>métricas na validação]
    V --> S[modelos.selecionar]
    S --> C{needs_recalibration?}
    C -->|sim| K[CalibratedClassifierCV<br/>FrozenEstimator, sigmoid]
    C -->|não| P[models/*.joblib<br/>+ manifest_modelos.json]
    K --> P
    V --> CSV1[reports/validacao.csv]
    M --> W[treino.estabilidade:<br/>janela crescente] --> CSV2[reports/estabilidade.csv]
    P --> R{teste_registro.json}
    T[(base_modelo<br/>teste)] --> Q
    R -->|primeira, repetição compatível<br/>ou nova avaliação explícita| Q[pontuação única do teste]
    Q --> BS[paired_bootstrap] --> CSV3[metricas_teste.csv<br/>diferencas_teste.csv]
    Q --> CP[capture_at_k<br/>calibration_table] --> CSV4[captura.csv<br/>calibracao.csv]
    A[(auditoria_cortes)] --> AU
    Q --> AU[group_audit] --> CSV5[auditoria.csv]
    Q --> PI[permutation_importance] --> CSV6[importancia.csv]
    Q --> CSV2
    Q --> POP[Completar relatório de população após verificação]
```

---

## Code Reuse Analysis

### Existing Components to Leverage

| Component | Location | How to Use |
| --------- | -------- | ---------- |
| `ler_base`, `FEATURES`, `CATEGORICAS`, `checar_colunas`, `LeakageError` | `src/projeto_a/variaveis.py` (feature 02) | Única porta de entrada dos modelos; `checar_colunas` antes de treinar e de pontuar |
| `CORTES` | `src/projeto_a/cortes.py` (feature 02) | Ordem dos cortes na estabilidade |
| `bucket` | `src/projeto_a/amostra.py` (feature 01) | Desempate na captura e na seleção do top 20% |
| `SEED`, `REPORTS_DIR`, `MODELS_DIR` | `src/projeto_a/config.py` (feature 01) | Semente e diretórios da execução |
| Gerador sintético | `tests/fixtures/sintetico.py` | Ganha um cenário volumoso com sinal plantado (T8) |
| `paired_bootstrap`, `capture_at_k`, `calibration_table`, `needs_recalibration`, `group_audit`, `build_logreg`, `build_hgb`, `RareGrouper` | Design do projeto-a-reclamacoes (AD-009) | Mesmos nomes e saídas, reescritos aqui |

### Integration Points

| System | Integration Method |
| ------ | ------------------ |
| scikit-learn 1.10 | Conferido rodando: `categorical_features="from_dtype"` (padrão), `ValueError` acima de 255 categorias, `TargetEncoder` (`shuffle` e `random_state` obsoletos: a semente vai no `StratifiedKFold` passado em `cv`), `CalibratedClassifierCV(FrozenEstimator(m), method="sigmoid")`, `IsotonicRegression(out_of_bounds="clip")`, `permutation_importance(scoring="average_precision")` |
| joblib | Vem com o scikit-learn; salva os modelos em `models/` |
| git | `git rev-parse HEAD` para o registro do teste; sem git, grava `desconhecido` |

---

## Components

### modelos

- **Purpose**: Candidatos com a mesma interface e a regra de escolha.
- **Location**: `src/projeto_a/modelos.py`
- **Interfaces**:
  - `RareGrouper(colunas: Sequence[str], min_count: int = 100, max_categories: int = 250)` é o passo `raras` dos dois pipelines. `fit` e `fit_transform` recebem `codigos` alinhados com as linhas de treino por `pipeline.fit(X, y, raras__codigos=codigos)`. Para cada coluna, ignorar vazios e contar pares distintos (categoria, código). Reter até 250 categorias com pelo menos 100 investidores, em ordem de frequência decrescente e nome crescente. Persistir apenas os níveis. `transform(X)` devolve a cópia com `CategoricalDtype` fixo, vazio em `ignorada` e categoria rara ou inédita em `outras`. Nenhum código entra em `X`, nos passos posteriores ou no modelo salvo. Reaprender o agrupamento em cada janela de estabilidade
  - `Recencia`: classificador do scikit-learn (`classes_`, `predict_proba`, `decision_function`). `fit` ajusta `IsotonicRegression(increasing=True, out_of_bounds="clip")` do alvo sobre `dias_desde_ultima_compra`; `decision_function` devolve os dias brutos
  - `signed_log1p(x)`: `np.sign(x) * np.log1p(np.abs(x))`; preserva NaN original, retorna valores finitos para entradas finitas e mantém o sinal
  - `build_logreg(seed: int) -> Pipeline`: `RareGrouper` → `ColumnTransformer` → `LogisticRegression(max_iter=1000, random_state=seed)`. O `ColumnTransformer` separa contagens/dias não negativos (`FunctionTransformer(np.log1p)`) dos valores monetários `valor_compras_3m`, `valor_compras_6m`, `valor_compras_12m`, `valor_saidas_12m` e `valor_a_vencer_6m` (`FunctionTransformer(signed_log1p)`). Em ambos os ramos seguem `SimpleImputer(strategy="median", add_indicator=True)` e `StandardScaler`. Frações vão só para `StandardScaler`; `uf` passa por `OneHotEncoder(handle_unknown="ignore")` e `profissao` por `TargetEncoder(cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=seed))`. Todos os ajustes dos transformadores usam somente treino
  - `build_hgb(learning_rate: float, max_leaf_nodes: int, seed: int) -> Pipeline`: `RareGrouper` → `HistGradientBoostingClassifier(learning_rate=learning_rate, max_leaf_nodes=max_leaf_nodes, categorical_features="from_dtype", max_iter=300, early_stopping=True, random_state=seed)`
  - `CANDIDATOS: tuple[str, ...]`, do mais simples ao mais complexo: `recencia`, `logistica`, `hgb_15_0.05`, `hgb_15_0.1`, `hgb_31_0.05`, `hgb_31_0.1`
  - `selecionar(pr_auc: Mapping[str, float], tol: float = 0.005) -> str` devolve o primeiro candidato com PR-AUC > máximo − `tol`. Aplicar ao conjunto completo para o escolhido, aos `hgb_*` para o boosting de referência e a todos exceto recência para o concorrente. Usar os mesmos escores de validação nas três chamadas. Se o escolhido for logística ou boosting, ele também será o concorrente
  - `ranking(modelo, X) -> np.ndarray`: `decision_function` na recência, `predict_proba(X)[:, 1]` nos demais
  - `impressao(contexto: Mapping[str, object]) -> str`: sha256 do JSON canônico (`sort_keys=True`, separadores fixos, UTF-8) do contexto descrito em Data Models; listas de recursos/modelos são ordenadas por id, FEATURES preserva sua ordem. Métricas não participam da identidade
- **Dependencies**: scikit-learn, numpy, pandas
- **Reuses**: `build_logreg`, `build_hgb`, `RareGrouper` (interfaces do projeto-a-reclamacoes)

### avaliacao

- **Purpose**: Métricas, bootstrap, captura, calibração e auditoria, como funções puras.
- **Location**: `src/projeto_a/avaliacao.py`
- **Interfaces**:
  - `METRICAS`: `pr_auc` = `average_precision_score` e `roc_auc` = `roc_auc_score` sobre o `ranking`; `brier` = `brier_score_loss` sobre a probabilidade
  - `paired_bootstrap(y, ranking: Mapping[str, np.ndarray], prob: Mapping[str, np.ndarray], n_boot: int = 1000, seed: int = 42) -> pd.DataFrame`: uma linha por (reamostragem, modelo, métrica). Cada reamostragem sorteia índices com `np.random.default_rng(seed)` e usa os mesmos índices em todos os modelos; uma reamostragem com uma só classe dá `NaN` nas métricas de ordenação
  - `resumir(boot, pontual) -> pd.DataFrame`: valor na amostra completa, percentis 2,5 e 97,5 e `n_boot_validos`
  - `diferencas(boot, pontual, pares, concorrente) -> pd.DataFrame` calcula, nesta ordem, `logistica - recencia`, `hgb_ref - recencia` e `hgb_ref - logistica`, com o id efetivo de `hgb_ref`. Por métrica e par, subtrair dentro de cada reamostragem válida para ambos, calcular IC e `ic_exclui_zero` e marcar `principal` apenas em `concorrente - recencia`. Brier menor é melhor
  - `ordenar(ranking, desempate) -> np.ndarray`: `np.lexsort((desempate, -ranking))`
  - `capture_at_k(y, ranking, desempate, ks=(0.05, 0.10, 0.20, 0.30)) -> pd.DataFrame`: contata `min(N, ceil(k × N))`
  - `calibration_table(y, prob, n_bins: int = 10) -> pd.DataFrame`: ordenação estável pela probabilidade e `np.array_split` em `n_bins` partes
  - `needs_recalibration(tabela, tol: float = 0.05) -> bool`
  - `group_audit(y, ranking, prob, selecionado, grupos: pd.DataFrame, min_n=100, min_pos=20, tol=0.05) -> pd.DataFrame`: uma linha por (dimensão, grupo). O `ranking` dá o PR-AUC: o da recência usa os dias brutos
  - Regra do resto (AD-014), por dimensão com 1 a 99 investidores sem taxa: refazer a conta de quem lê o relatório. Para cada grupo com taxa, listar os números de positivos (de 20 a n) que dão a taxa arredondada; para grupo com n e sem taxa, de 0 a 19. O total do corte menos esses limites dá o intervalo possível do resto. Fazer a mesma conta para os selecionados no top 20%, com `taxa_selecao_top20`: de 0 a n em cada grupo. E para a soma das probabilidades previstas, com `prob_media` mais ou menos meia unidade da última casa, dentro de 0 a 1; grupo com n e sem taxa vai de 0 a n. Publicar com 3 casas se os três intervalos cobrem de 0 ao tamanho do resto; senão com 2; senão deixar as taxas vazias. `n` e `relevante` ficam
- **Dependencies**: scikit-learn (métricas), numpy, pandas
- **Reuses**: interfaces do projeto-a-reclamacoes (AD-009)

### treino

- **Purpose**: Comando `treinar` (MOD-01 a MOD-06, EST-01).
- **Location**: `src/projeto_a/treino.py`
- **Interfaces**:
  - `treinar(base: pd.DataFrame, seed: int = 42) -> ResultadoTreino` ajusta seis candidatos só no treino. Guarda as métricas dos seis na validação antes do calibrador, inclusive captura a 10% com o desempate de AVA-05. Define escolhido, concorrente e boosting de referência e decide a recalibração do escolhido na validação. Devolve os modelos-base, o calibrado se houver e a tabela de validação
  - `estabilidade(base: pd.DataFrame, escolhido: str, seed: int = 42) -> pd.DataFrame` percorre cada corte até a validação. No primeiro, só recência, sem Brier. Depois, para cada id distinto entre recência e escolhido, ajustar nos treinos anteriores e medir em i. Antes do teste usar probabilidade sem calibrador (`calibrado = false`)
  - `rodar_treino(conn, models_dir: Path, reports_dir: Path) -> list[Path]` chama `exigir_base_atual` e captura `versao_modelagem`. Lê só treino/validação, chama `treinar` e `estabilidade` e monta o contexto com as versões gravadas na carga e na base. Confere as versões ao final, calcula a impressão e preenche a linha escolhida de `validacao.csv`. Publica modelos e manifesto juntos após sucesso. Em `all` os destinos são os diretórios isolados da execução
- **Dependencies**: `modelos`, `avaliacao`, `variaveis`, joblib
- **Reuses**: —

### avaliacao_teste

- **Purpose**: Comando `avaliar-teste` (AVA-01 a AVA-08, EST-02, AUD-01 a AUD-03).
- **Location**: `src/projeto_a/avaliacao_teste.py`
- **Interfaces**:
  - `verificar_registro(registro: list[dict], impressao: str, nova: bool) -> str` devolve `primeira` sem entrada, `nova` com autorização ou `repetida` quando coincide com a última impressão. Caso contrário levanta `TesteJaAvaliado`. Uma retomada completa somente a entrada do mesmo contexto. Nunca preencher uma entrada antiga com outro contexto
  - `rodar_avaliacao(conn, models_dir: Path, reports_dir: Path, nova_avaliacao: bool = False, registro_path: Path | None = None, adiar_conclusao: bool = False) -> list[Path]`. O registro padrão é `reports_dir / "teste_registro.json"`. Em `all` receber o caminho persistente separado dos relatórios temporários e `adiar_conclusao=True`. Ordem fixa
    1. Chamar `exigir_base_atual`. Conferir `versao_modelagem`, proveniência, calendário, FEATURES, configurações e parâmetros dos três modelos com `manifest_modelos.json`. Conferir também que `populacao_cortes.csv` e `estabilidade.csv` existem com os cortes atuais, porque o teste os completa: faltar um deles só depois de pontuar gastaria a avaliação. Recalcular a impressão e conferir o registro antes de acessar o teste. A opção `--nova-avaliacao` nunca dispensa a verificação das versões.
    2. Na primeira avaliação ou em `nova`, persistir por substituição atômica a entrada com contexto, impressão, referências de validação e campos de teste vazios. Na repetição, conferir a validação contra `validacao_referencia` com `atol=1e-4` e `rtol=0`. A entrada completa não muda.
    3. Ler o teste, rodar `checar_colunas` e pontuar uma vez (ranking e probabilidade por modelo).
    4. Gerar em temporários bootstrap, comparações, captura, calibração, auditoria, importância e estabilidade. Na estabilidade substituir as chaves de teste de recência e escolhido, sem duplicatas. Para entrada completa, conferir `metricas_teste.csv` contra `metricas_referencia` com mesmas chaves, contagens e posições ausentes, valores/IC com `atol=1e-4`, `rtol=0`. Divergência levanta `DivergenciaReproducao` e descarta os temporários.
    5. Após as conferências, chamar `completar_populacao_teste` da feature 02 na cópia temporária de `populacao_cortes.csv`. Conferir de novo a base e a versão do código, que não podem ter mudado. Publicar o conjunto, com a população por último, e completar somente uma entrada incompleta com referências e sha256 de `metricas_teste.csv`. Em `all` adiar a promoção e a conclusão até o sucesso da última etapa (EXE-01). Uma entrada completa permanece intacta, inclusive data e commit.
  - `concluir_registro(registro_path, impressao, metricas_path)` confere se a última entrada corresponde à impressão esperada. Se estiver incompleta, grava as referências e o hash das métricas por substituição atômica. Uma entrada completa é preservada. Em modo adiado, a feature 04 chama essa mesma função ao final da publicação
  - A auditoria lê `auditoria_cortes` do corte de teste numa consulta separada e junta por código depois da pontuação. O top 20% é o do modelo escolhido, na ordem de `ordenar`
  - A importância usa no máximo 50.000 linhas sorteadas com a semente 42 e o pipeline escolhido sem calibrador (a sigmoide não muda a ordem, então o AP é o mesmo)
- **Dependencies**: `modelos`, `avaliacao`, `variaveis`, `amostra`, `subprocess` (git)
- **Reuses**: —

### CLI

- `treinar`; `avaliar-teste [--nova-avaliacao]`. Código 1 para `LeakageError`, `TesteJaAvaliado`, `DivergenciaReproducao`, base/metadados ausentes ou incompatíveis e modelos ausentes, sempre com a instrução do próximo passo.

---

## Data Models

Todos os CSVs usam `float_format="%.6f"` e ordem fixa de linhas, para que duas execuções deem o mesmo texto.

| Arquivo | Colunas |
| ------- | ------- |
| `validacao.csv` | `modelo, cortes_de_treino, n, taxa_base, pr_auc, roc_auc, brier, captura_10, escolhido, concorrente, recalibrado, impressao` (métricas pré-calibração, impressão só na linha escolhida) |
| `estabilidade.csv` | `corte, papel, modelo, cortes_de_treino, n, taxa_base, pr_auc, roc_auc, brier, captura_10, calibrado` |
| `metricas_teste.csv` | `modelo, metrica, valor, ic_inf, ic_sup, n_boot_validos` |
| `diferencas_teste.csv` | `par, metrica, diferenca, ic_inf, ic_sup, ic_exclui_zero, n_boot_validos, principal` |
| `captura.csv` | `modelo, k, n_contatados, positivos_capturados, captura, precisao, lift, teto` |
| `calibracao.csv` | `modelo, bin, suprimido, n, prob_media, taxa_observada, diferenca, brier`. Aplicar AD-008 ao exportar: com n < 100 a linha sai só com `n`. Somente `bin = todos` traz o Brier do modelo |
| `importancia.csv` | `variavel, queda_media, queda_desvio` |
| `auditoria.csv` | `dimensao, grupo, suprimido, n, positivos, taxa_base, prob_media, diferenca, pr_auc, recall_top20, taxa_selecao_top20, relevante` |

`models/manifest_modelos.json`: `{contexto, impressao}`. O contexto contém:

- `dados`: lista ordenada de `(dataset, recurso_id, sha256)` de todos os arquivos efetivamente carregados, copiada de `metadados_pipeline['base']`; URL, tamanho e datas de publicação continuam disponíveis na proveniência, mas não definem a identidade do conteúdo.
- `amostra` inclui pct e sal. `cortes` inclui papéis e todas as datas, inclusive `inicio_vencimentos` e m. Registrar também `features` em ordem, `codigo_compra`, `inicio_cobertura` e `fim_cobertura`.
- `pipeline` contém `versao_carga` e `versao_base` copiadas dos metadados válidos e `versao_modelagem` capturada no treino (AD-010). As versões locais servem para conferir as registradas. É proibido atribuir a uma tabela antiga o hash do código atual. O commit do git é informativo.
- `modelos`: recência, logística e o boosting de referência escolhido, com ids, hiperparâmetros efetivos do estimador/pré-processamento, sementes e ativação/método/hiperparâmetros do calibrador; `escolhido` e `concorrente` registram os ids definidos na validação. Representar configuração por primitivas JSON, listas/mapas e nomes qualificados de classes/funções, sem objetos ou coeficientes aprendidos. Não incluir métricas de validação, timestamps ou bytes da serialização. Configuração de bootstrap e avaliação também integra o contexto.

`teste_registro.json`: lista de entradas `{data, commit, modelo, contexto, impressao, validacao_referencia, metricas_referencia, sha256_metricas}`. `validacao_referencia` guarda cortes de treino, n, taxa base, PR-AUC, ROC-AUC, Brier e captura a 10% dos três modelos avaliados antes da recalibração; `metricas_referencia` guarda as linhas agregadas de `metricas_teste.csv`. Só esses dois conjuntos numéricos usam tolerância; a identidade do contexto exige igualdade exata. Nenhum desses arquivos contém linhas de investidores.

---

## Error Handling Strategy

| Error Scenario | Handling | User Impact |
| -------------- | -------- | ----------- |
| `base_modelo` vazia, sem um papel ou sem metadados válidos | `ErroDados("rode variaveis antes")` | Código 1 com a instrução |
| `models/` ou `validacao.csv` ausente | Para antes de ler o teste | Código 1 pedindo `treinar` |
| Registro com outra impressão | `TesteJaAvaliado`, sem ler o teste | Código 1 explicando `--nova-avaliacao` |
| Versão ou artefato incompatível | Parar antes de ler o teste, inclusive com `--nova-avaliacao` | Código 1 pedindo `carregar` para carga desatualizada, `variaveis` para base desatualizada ou `treinar` para modelo incompatível com base válida |
| Mesmo contexto, métricas fora da tolerância | `DivergenciaReproducao`; preserva registro e saídas anteriores | Código 1; investigar a diferença e registrar nova avaliação explicitamente se necessária |
| Falha no meio de `treinar` | Arquivos temporários descartados | `models/` anterior intacto |
| Falha no meio de `avaliar-teste` | Uma entrada nova permanece incompleta, com `sha256_metricas` vazio; uma entrada já concluída e suas saídas anteriores permanecem intactas | Rodar de novo com o mesmo contexto permite concluir a entrada incompleta ou verificar a reprodução da concluída |
| Reamostragem com uma só classe | `NaN` e contagem em `n_boot_validos` | IC calculado com as válidas |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| ------- | -------------------- | ------ | ---------- |
| Profissão com mais de 255 valores | `modelos.RareGrouper` | O boosting falha com `ValueError` (conferido) | Agrupamento aprendido no treino, máximo de 250 categorias |
| Bytes do modelo e previsões exatas variam entre máquinas | `modelos.impressao` | Registro bloquearia uma reprodução legítima | Identidade por dados/configuração/versão; métricas verificadas separadamente com tolerância absoluta de 1e-4 |
| Dados revisados só no teste ou mudança em modelo de comparação | `avaliacao_teste` | Resultado novo seria apresentado como repetição | Contexto inclui a carga inteira e os três modelos; mudança exige nova entrada antes de ler o teste |
| Valor monetário negativo aceito na carga | `modelos.build_logreg` | `log1p` comum produziria NaN ou infinito | Ramo monetário usa `signed_log1p`, com casos −2, −1, 0, positivo e ausência no teste |
| Bootstrap lento: 1.000 × 3 modelos × 2 métricas de ordenação | `avaliacao.paired_bootstrap` | Pode estourar 1 hora (RNF02) | Tempo registrado em `tempos.csv` (feature 04); se estourar, limitar linhas por reamostragem como o `max_rows` do projeto-a-reclamacoes, com nota no README |
| Desvio observado no teste acima de 0,05 | `avaliacao_teste` | Interpretação excessiva de probabilidades | Publicar o desvio e a decisão tomada na validação. Manter o modelo congelado |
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
| Registro gravado antes da pontuação | Entrada com `sha256_metricas` vazio | Uma falha não abre brecha para avaliar outro contexto sem registro |
