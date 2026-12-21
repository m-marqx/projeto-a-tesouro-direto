# 03 — Modelos e avaliação: três modelos, teste único com IC, captura, calibração, estabilidade e auditoria — Specification

**Status**: Draft
**PRD**: Projeto A (RF08, RF09, RF10, RF11, RF12; critérios de aceite de PR-AUC com IC, Brier e calibração, captura com 10% e 20%, métricas por corte e auditoria)
**Scope**: Complex

## Problem Statement

A área de relacionamento precisa saber se o modelo escolhe melhor que a regra de recência ("quem está parado há mais tempo") e quanto isso rende numa campanha que alcança 10% ou 20% da base. O número só vale com intervalo de confiança e probabilidades calibradas. Também é preciso mostrar que o desempenho se mantém no tempo e não piora para algum grupo. O corte de teste é usado uma única vez.

## Goals

- [ ] `python -m projeto_a treinar` treina recência, regressão logística e gradient boosting nos cortes de treino, escolhe pelo corte de validação e grava `reports/validacao.csv` e `reports/estabilidade.csv`.
- [ ] `python -m projeto_a avaliar-teste` pontua o corte de teste uma vez e grava `reports/metricas_teste.csv`, `reports/diferencas_teste.csv`, `reports/captura.csv`, `reports/calibracao.csv`, `reports/importancia.csv` e `reports/auditoria.csv`.
- [ ] A diferença de PR-AUC entre o melhor modelo e a recência tem IC de 95% publicado, acima de zero ou não.

## Out of Scope

| Feature | Reason |
| ------- | ------ |
| Produção e integração com sistemas | Não objetivo do PRD |
| Efeito causal e uplift | Não objetivo do PRD |
| Redes neurais | Não objetivo do PRD |
| Prever o valor aplicado | Não objetivo do PRD |
| Janelas de alvo de 3 e 12 meses | Feature 05 (RF13) |
| Figuras e README | Feature 04 |

---

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --------------------- | -------------- | --------- | ---------- |
| Retreino antes do teste | Não há retreino. O modelo avaliado no teste é o escolhido na validação, treinado nos 3 cortes de treino, com o calibrador (se houver) ajustado na validação | Separação limpa; um calibrador ajustado na validação continua válido para o mesmo modelo | n |
| Critério de escolha | Maior PR-AUC na validação; diferença < 0,005 para um modelo mais simples escolhe o mais simples (recência < logística < boosting) | Determinístico; prefere o simples quando empata | n |
| Configurações do boosting | `HistGradientBoostingClassifier` com `learning_rate` ∈ {0,05; 0,1} × `max_leaf_nodes` ∈ {15; 31}, `max_iter=300`, `early_stopping=True`, `random_state=42` | Grade pequena, escolhida na validação | n |
| Regressão logística | Numéricas: `log1p` nas contagens, valores e dias, imputação pela mediana com indicador de ausência, `StandardScaler`; `uf` one-hot (`handle_unknown="ignore"`); `profissao` com `TargetEncoder` nos padrões (`cv=5`, `smooth="auto"`); `LogisticRegression(max_iter=1000)` | Linha de base linear interpretável. No scikit-learn 1.10, `shuffle` e `random_state` do `TargetEncoder` estão obsoletos (conferido) | n |
| Categóricas no boosting | `uf` e `profissao` como `category` do pandas, com `categorical_features="from_dtype"` | É o padrão no scikit-learn 1.10 e aceita valor ausente (conferido rodando) | n |
| Categorias raras | Aprendidas no treino, para os dois modelos: menos de 100 investidores, ou fora das 250 mais frequentes, viram `outras`; vazio vira `ignorada`; categoria nova na validação ou no teste vira `outras` | O boosting recusa categórica com mais de 255 valores (conferido: `ValueError` com 300 categorias), e a profissão pode passar disso | n |
| Probabilidade da recência | `IsotonicRegression(increasing=True, out_of_bounds="clip")` do alvo sobre `dias_desde_ultima_compra`, ajustada nos cortes de treino. PR-AUC, ROC-AUC e captura usam os dias brutos | O Brier exige probabilidade; os empates da isotônica distorceriam o ranking | n |
| Recalibração | Decidida só na validação: recalibra se algum decil tem \|observado − previsto\| > 0,05. Usa sigmoide com `CalibratedClassifierCV(FrozenEstimator(modelo), method="sigmoid")` ajustado na validação. O teste só reporta | O teste não decide nada; API conferida no Context7 | n |
| Bootstrap | 1.000 reamostragens das linhas do teste, com os mesmos índices para todos os modelos, semente 42 e IC percentil de 2,5% a 97,5%. Reamostragem em que uma métrica fica indefinida é descartada e contada | Comparação pareada do PRD | n |
| Empate na captura | Ordena pelo escore decrescente e desempata pelo bucket do código (AD-007) crescente; contata `ceil(k × N)` investidores | A recência tem muitos empates em dias inteiros | n |
| Bins da calibração | 10 bins com o mesmo número de investidores, pela probabilidade prevista | Padrão de tabela por decil | n |
| Estabilidade | Janela crescente: cada corte i (2º e 3º de treino e validação) é pontuado pela configuração escolhida treinada nos cortes de treino anteriores a i. No 1º corte entra só a recência, sem Brier. A linha do teste vem da avaliação única | Métrica dentro da amostra seria otimista | n |
| Importância por permutação | No teste, depois da avaliação; `scoring="average_precision"`, `n_repeats=5`, até 50.000 linhas sorteadas com semente 42 | Descritiva; não muda nenhuma decisão | n |
| Auditoria | Gênero (M, F), faixa etária e região do corte (feature 02); grupo com n < 100 suprimido por inteiro (AD-008); com menos de 20 positivos, só as métricas ficam vazias; `relevante` quando \|previsto − observado\| > 0,05 ou \|recall com 20% − recall global com 20%\| > 0,05 | Limiares do design do projeto-a-reclamacoes | n |
| Uso único do teste | `reports/teste_registro.json` guarda a impressão digital do modelo: sha256 do JSON com nome, hiperparâmetros, `recalibrado` e PR-AUC, ROC-AUC e Brier na validação arredondados a 4 casas. Mesma impressão: nova execução permitida, registro intacto. Outra impressão: só com `--nova-avaliacao`, que acrescenta uma entrada que o README precisa citar | "Usado uma única vez" (PRD) sem impedir a reprodução. Os bytes do arquivo e as previsões exatas podem variar entre máquinas e bibliotecas numéricas; métricas agregadas a 4 casas só mudam quando o modelo muda | n |

**Open questions:** none — all resolved or logged above.

---

## User Stories

### P1: Treinar e escolher o modelo ⭐ MVP

**User Story**: Como cientista de dados, quero comparar a regra de recência com dois modelos no corte de validação e escolher um por regra fixa, sem tocar no teste.

**Why P1**: RF08.

**Acceptance Criteria**:

1. WHEN `treinar` roda THEN system SHALL ler `base_modelo` dos papéis `treino` e `validacao` com `variaveis.ler_base`, chamar `checar_colunas` e treinar recência (isotônica), logística e as 4 configurações de boosting só nos cortes de treino.
2. WHEN os modelos são avaliados na validação THEN `reports/validacao.csv` SHALL ter uma linha por modelo e configuração com PR-AUC (`average_precision_score`), ROC-AUC, Brier e a coluna `escolhido`, verdadeira em exatamente uma linha conforme o critério de escolha.
3. WHEN o melhor PR-AUC supera o de um modelo mais simples por menos de 0,005 THEN system SHALL escolher o mais simples.
4. WHEN o modelo escolhido tem algum decil da validação com \|observado − previsto\| > 0,05 THEN system SHALL ajustar o calibrador sigmoide na validação e gravar `recalibrado = true` em `validacao.csv`. Caso contrário, SHALL gravar `false`.
5. WHEN `treinar` termina THEN os modelos SHALL estar em `models/` (fora do git), com a impressão digital do modelo escolhido em `validacao.csv`.
6. WHEN `treinar` roda duas vezes com os mesmos dados THEN `validacao.csv` SHALL ser idêntico.

**Independent Test**: Base sintética com sinal conhecido (alvo depende da recência e de um valor): o boosting ou a logística supera a recência na validação, e a escolha segue a regra.

---

### P1: Avaliação única no teste com IC ⭐ MVP

**User Story**: Como gestor, quero o desempenho no período nunca visto, com intervalo de confiança para a diferença contra a regra atual.

**Why P1**: RF09 e o principal critério de aceite do PRD.

**Acceptance Criteria**:

1. WHEN `avaliar-teste` roda sem `reports/teste_registro.json` THEN system SHALL pontuar o corte de teste e criar o registro com data, commit do git, impressão digital do modelo e sha256 de `metricas_teste.csv`. WHEN o registro tem a mesma impressão THEN system SHALL pontuar de novo sem mudar o registro e SHALL avisar se o sha256 de `metricas_teste.csv` mudou.
2. WHEN o registro tem outra impressão THEN system SHALL sair com código 1, sem pontuar, a menos que receba `--nova-avaliacao`, que acrescenta uma entrada ao registro.
3. WHEN as métricas são calculadas THEN `reports/metricas_teste.csv` SHALL ter, para recência, logística e o boosting escolhido, PR-AUC, ROC-AUC e Brier com IC de 95% do bootstrap pareado.
4. WHEN as diferenças são calculadas THEN `reports/diferencas_teste.csv` SHALL ter, para cada métrica, os pares escolhido − recência e escolhido − outro modelo, com diferença, IC, `ic_exclui_zero` e o número de reamostragens válidas.
5. WHEN o mesmo modelo é avaliado duas vezes THEN os CSVs SHALL ser idênticos.

**Independent Test**: Escores idênticos para dois modelos dão diferença 0 com IC [0; 0]; um escore perfeito contra um aleatório dá IC da diferença acima de zero; o registro bloqueia um segundo modelo.

---

### P1: Captura, lift e calibração ⭐ MVP

**User Story**: Como analista de CRM, quero saber quantos dos que vão parar eu alcanço contatando 5%, 10%, 20% ou 30% da base, e se a probabilidade pode ser lida como chance real.

**Why P1**: RF10; é a tradução do resultado em decisão (objetivo 4 do PRD).

**Acceptance Criteria**:

1. WHEN `capture_at_k` recebe y = [1, 1, 0, 0, 1, 0, 0, 0, 0, 0], escores em que os dois maiores são os dois primeiros positivos e k = 0,2 THEN SHALL devolver n = 2, captura 0,6667, precisão 1,0 e lift 3,3333.
2. WHEN há empate de escore na fronteira do top-k THEN a ordem SHALL ser pelo bucket do código crescente, e o resultado SHALL ser o mesmo em execuções repetidas.
3. WHEN `avaliar-teste` roda THEN `reports/captura.csv` SHALL ter, por modelo e k ∈ {5%, 10%, 20%, 30%}: n contatados, positivos capturados, captura, precisão, lift e teto (min(1, n ÷ positivos)).
4. WHEN `calibration_table` roda THEN SHALL devolver 10 bins com o mesmo número de linhas (±1), cada um com n, probabilidade média, taxa observada e diferença. `reports/calibracao.csv` SHALL trazer esses bins por modelo e o Brier geral.
5. WHEN `needs_recalibration` recebe uma tabela com algum \|diferença\| > 0,05 THEN SHALL devolver verdadeiro; caso contrário, falso.

**Independent Test**: Casos conhecidos dos AC1 e AC5; probabilidades perfeitamente calibradas por construção dão diferença próxima de zero em todos os bins.

---

### P2: Estabilidade no tempo

**User Story**: Como avaliador, quero ver o desempenho em cada corte, para saber se o modelo se mantém quando os juros e os títulos mudam.

**Why P2**: RF11 é Importante no PRD.

**Acceptance Criteria**:

1. WHEN `treinar` roda THEN `reports/estabilidade.csv` SHALL ter, para os cortes 2024-11-30, 2025-05-31 e 2025-11-30, a configuração escolhida treinada nos cortes de treino anteriores e a recência, com n, taxa base, PR-AUC, ROC-AUC, Brier e captura com 10%. Para 2024-05-31, só a recência, com Brier vazio.
2. WHEN `avaliar-teste` roda THEN system SHALL acrescentar a linha do corte de teste a partir da avaliação única, sem nova pontuação.

**Independent Test**: Base sintética com o sinal invertido num corte: a queda aparece só naquele corte.

---

### P2: Importância e auditoria por grupo

**User Story**: Como gestor e como avaliador, quero saber quais variáveis pesam e se o modelo erra mais para algum gênero, faixa etária ou região.

**Why P2**: RF12 é Importante no PRD, e o critério de aceite pede a auditoria publicada.

**Acceptance Criteria**:

1. WHEN `avaliar-teste` termina THEN `reports/importancia.csv` SHALL listar as 21 variáveis com média e desvio da queda de PR-AUC por permutação, em ordem decrescente.
2. WHEN a auditoria roda THEN `reports/auditoria.csv` SHALL ter, por grupo de gênero, faixa etária e região: n, positivos, taxa base, probabilidade média, diferença previsto − observado, PR-AUC, recall com o top 20% global, taxa de seleção no top 20% e `relevante`.
3. WHEN um grupo tem n < 100 THEN a linha SHALL trazer só o nome do grupo e `suprimido = verdadeiro` (AD-008). WHEN tem n ≥ 100 e menos de 20 positivos THEN n e positivos SHALL aparecer e as métricas SHALL ficar vazias.
4. WHEN a auditoria junta `auditoria_cortes` à pontuação THEN essa junção SHALL acontecer só neste passo, depois da pontuação, e as colunas da auditoria SHALL NOT entrar no modelo.

**Independent Test**: Fixture com um grupo pequeno (suprimido) e um grupo em que o escore é ruído (sinalizado como relevante).

---

## Implicit-Requirement Dimensions Sweep

| Dimension | Coverage |
| --------- | -------- |
| Input validation & bounds | `checar_colunas` antes de treinar; probabilidades em [0, 1]; k em (0, 1] (MOD-01, AVA-05) |
| Failure / partial-failure states | `treinar` grava em arquivos temporários e só substitui `models/` ao fim; `avaliar-teste` grava o registro depois dos CSVs |
| Idempotency / retry / duplicate handling | Sementes fixas; mesmo modelo dá os mesmos CSVs (MOD-06, AVA-04) |
| Auth boundaries & rate limits | N/A: execução local |
| Concurrency / ordering | N/A: execução sequencial |
| Data lifecycle / expiry | `models/` local e fora do git; `reports/` só com agregados (AD-008) |
| Observability | Logs com tempo por etapa; todos os números em CSV |
| External-dependency failure | N/A: não há chamada externa |
| State-transition integrity | Registro do teste: "não avaliado" → "avaliado (impressão H)"; outra impressão só com `--nova-avaliacao` (AVA-01) |

---

## Edge Cases

- WHEN uma reamostragem do bootstrap não tem positivo THEN SHALL ser descartada para a métrica indefinida e contada em `n_boot_validos`.
- WHEN um grupo da auditoria só tem negativos THEN PR-AUC SHALL ficar vazio.
- WHEN `ceil(k × N)` passa de N THEN system SHALL contatar N.
- WHEN a validação não pede recalibração THEN `calibracao.csv` do teste SHALL usar as probabilidades sem calibrador.
- WHEN `models/` não existe ao rodar `avaliar-teste` THEN system SHALL sair com código 1 pedindo `treinar`.

---

## Requirement Traceability

| Requirement ID | Story | PRD | Phase | Status |
| -------------- | ----- | --- | ----- | ------ |
| MOD-01 | P1: Treinar (AC1) | RF08 | Tasks | In Tasks |
| MOD-02 | P1: Treinar (AC2) | RF08 | Tasks | In Tasks |
| MOD-03 | P1: Treinar (AC3) | RF08 | Tasks | In Tasks |
| MOD-04 | P1: Treinar (AC4) | RF10, critério de calibração | Tasks | In Tasks |
| MOD-05 | P1: Treinar (AC5) | RNF06 | Tasks | In Tasks |
| MOD-06 | P1: Treinar (AC6) | RNF01 | Tasks | In Tasks |
| AVA-01 | P1: Teste (AC1, AC2) | RF09 | Tasks | In Tasks |
| AVA-02 | P1: Teste (AC3) | RF09 | Tasks | In Tasks |
| AVA-03 | P1: Teste (AC4) | RF09, critério de PR-AUC | Tasks | In Tasks |
| AVA-04 | P1: Teste (AC5) | RNF01 | Tasks | In Tasks |
| AVA-05 | P1: Captura (AC1, AC2) | RF10 | Tasks | In Tasks |
| AVA-06 | P1: Captura (AC3) | RF10, critério de captura | Tasks | In Tasks |
| AVA-07 | P1: Captura (AC4) | RF10, critério de calibração | Tasks | In Tasks |
| AVA-08 | P1: Captura (AC5) | RF10 | Tasks | In Tasks |
| EST-01 | P2: Estabilidade (AC1) | RF11, critério por corte | Tasks | In Tasks |
| EST-02 | P2: Estabilidade (AC2) | RF11 | Tasks | In Tasks |
| AUD-01 | P2: Importância (AC1) | RF12 | Tasks | In Tasks |
| AUD-02 | P2: Auditoria (AC2, AC3) | RF12, critério de auditoria | Tasks | In Tasks |
| AUD-03 | P2: Auditoria (AC4) | RF12, RNF03 | Tasks | In Tasks |

**Coverage:** 19 total, 19 mapped to tasks, 0 unmapped.

---

## Success Criteria

- [ ] `diferencas_teste.csv` traz a diferença de PR-AUC escolhido − recência com IC de 95%.
- [ ] Captura com 10% e 20% e o lift publicados para os três modelos.
- [ ] Calibração por decil publicada, sem desvio acima de 0,05 ou com a recalibração da validação documentada.
- [ ] `estabilidade.csv` com os 5 cortes.
- [ ] `auditoria.csv` com os grupos relevantes sinalizados.
- [ ] `teste_registro.json` com uma única entrada.
