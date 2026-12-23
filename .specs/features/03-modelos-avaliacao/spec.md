# 03 — Modelos e avaliação: três modelos, teste único com IC, captura, calibração, estabilidade e auditoria — Specification

**Status**: Draft
**PRD**: Projeto A (RF08, RF09, RF10, RF11, RF12; critérios de aceite de PR-AUC com IC, Brier e calibração, captura com 10% e 20%, métricas por corte e auditoria)
**Scope**: Complex

## Problem Statement

A área de relacionamento precisa saber se o modelo escolhe melhor que a regra de recência ("quem está parado há mais tempo") e quanto isso rende numa campanha que alcança 10% ou 20% da base. O número só vale com intervalo de confiança e probabilidades calibradas. Também é preciso mostrar que o desempenho se mantém no tempo e não piora para algum grupo. O corte de teste é usado uma única vez.

## Goals

- [ ] `python -m projeto_a treinar` treina recência, regressão logística e gradient boosting nos cortes de treino, escolhe pelo corte de validação e grava `reports/validacao.csv` e `reports/estabilidade.csv`.
- [ ] `python -m projeto_a avaliar-teste` pontua o corte de teste uma vez, completa `reports/populacao_cortes.csv` e grava `reports/metricas_teste.csv`, `reports/diferencas_teste.csv`, `reports/captura.csv`, `reports/calibracao.csv`, `reports/importancia.csv` e `reports/auditoria.csv`.
- [ ] A diferença de PR-AUC entre o concorrente definido na validação e a recência tem IC de 95% publicado, com o vencedor operacional identificado separadamente.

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
| Critério de escolha | Escolher o modelo mais simples com PR-AUC estritamente maior que o máximo de validação menos 0,005. Ordem de simplicidade em `CANDIDATOS`. Aplicar a regra também só aos boostings para definir o representante e a todos os candidatos exceto recência para definir o concorrente principal | O concorrente é escolhido sem consultar o teste, inclusive se a recência vencer | n |
| Configurações do boosting | `HistGradientBoostingClassifier` com `learning_rate` ∈ {0,05; 0,1} × `max_leaf_nodes` ∈ {15; 31}, `max_iter=300`, `early_stopping=True`, `random_state=42` | Grade pequena, escolhida na validação | n |
| Regressão logística | Contagens e dias não negativos: `log1p`; valores monetários: `signed_log1p(x) = sign(x) × log1p(abs(x))`. Depois, imputação pela mediana com indicador de ausência e `StandardScaler`; frações só escaladas. `uf` one-hot (`handle_unknown="ignore"`); `profissao` com `TargetEncoder(smooth="auto")` com 5 dobras de `StratifiedKFold` embaralhadas pela semente, porque `shuffle` e `random_state` do próprio encoder estão obsoletos; `LogisticRegression(max_iter=1000)` | Preserva valores negativos aceitos pela carga, sem produzir infinito ou convertê-los em ausência. Valores originalmente ausentes continuam ausentes até a imputação | y |
| Categóricas no boosting | `uf` e `profissao` como `category` do pandas, com `categorical_features="from_dtype"` | É o padrão no scikit-learn 1.10 e aceita valor ausente (conferido rodando) | n |
| Categorias raras | Para UF e profissão, contar investidores distintos por categoria em cada ajuste de treino. Manter até 250 categorias com pelo menos 100 investidores, em ordem de contagem decrescente e nome crescente. Vazio vira `ignorada`. Demais categorias e inéditas viram `outras` | Repetir um código em vários cortes não aumenta sua contagem na mesma categoria. Máximo de 252 níveis | n |
| Probabilidade da recência | `IsotonicRegression(increasing=True, out_of_bounds="clip")` do alvo sobre `dias_desde_ultima_compra`, ajustada nos cortes de treino. PR-AUC, ROC-AUC e captura usam os dias brutos | O Brier exige probabilidade; os empates da isotônica distorceriam o ranking | n |
| Recalibração | Decidida só na validação: recalibra se algum decil tem \|observado − previsto\| > 0,05. Usa sigmoide com `CalibratedClassifierCV(FrozenEstimator(modelo), method="sigmoid")` ajustado na validação. O teste só reporta | O teste não decide nada; API conferida no Context7 | n |
| Bootstrap | 1.000 reamostragens das linhas do teste, com os mesmos índices para todos os modelos, semente 42 e IC percentil de 2,5% a 97,5%. Reamostragem em que uma métrica fica indefinida é descartada e contada | Comparação pareada do PRD | n |
| Empate na captura | Ordena pelo escore decrescente e desempata pelo bucket do código (AD-007) crescente; contata `ceil(k × N)` investidores | A recência tem muitos empates em dias inteiros | n |
| Bins da calibração | 10 bins com o mesmo número de investidores, pela probabilidade prevista | Padrão de tabela por decil | n |
| Estabilidade | Janela crescente. No primeiro treino só recência, sem Brier. Nos demais cortes uma linha por modelo distinto entre escolhido e recência. Cada ajuste de treino usa apenas cortes anteriores ao avaliado. No teste reaproveitar a avaliação única | Evita duplicatas se a recência vencer | n |
| Importância por permutação | No teste, depois da avaliação; `scoring="average_precision"`, `n_repeats=5`, até 50.000 linhas sorteadas com semente 42 | Descritiva; não muda nenhuma decisão | n |
| Auditoria | Gênero (M, F), faixa etária e região do corte (feature 02); grupo com n < 100 suprimido por inteiro (AD-008); com menos de 20 positivos, só as métricas ficam vazias; `relevante` quando \|previsto − observado\| > 0,05 ou \|recall com 20% − recall global com 20%\| > 0,05 | Limiares do design do projeto-a-reclamacoes | n |
| Uso único do teste | `reports/teste_registro.json` identifica o contexto completo da avaliação: arquivos efetivamente carregados (dataset, recurso, sha256), pct/sal, cortes e janelas, FEATURES em ordem, código de compra, cobertura, versões efetivas de carga, base e modelagem com dependências, escolhido, concorrente e configuração/semente/calibrador dos três modelos avaliados. A impressão é do JSON canônico desse contexto; métricas, datas de execução e bytes do modelo serializado não fazem parte dela | Dados revisados só no teste ou mudança em um modelo de comparação também exigem nova entrada. A reprodução usa o mesmo contexto e confere as métricas separadamente com `atol=1e-4`, `rtol=0` | y |

**Open questions:** none — all resolved or logged above.

---

## User Stories

### P1: Treinar e escolher o modelo ⭐ MVP

**User Story**: Como cientista de dados, quero comparar a regra de recência com dois modelos no corte de validação e escolher um por regra fixa, sem tocar no teste.

**Why P1**: RF08.

**Acceptance Criteria**:

1. WHEN `treinar` roda THEN system SHALL validar a cadeia de versões e metadados até `base` (AD-010), ler somente os papéis `treino` e `validacao` com `variaveis.ler_base`, chamar `checar_colunas` e ajustar recência (isotônica), logística e as 4 configurações de boosting somente nos cortes de treino. Os transformadores aprendidos também SHALL usar só treino. O agrupamento conta códigos distintos por categoria. Usar códigos apenas como metadados desse ajuste, fora de `X` e dos artefatos aprendidos. Cada boosting SHALL receber explicitamente seu `learning_rate` e `max_leaf_nodes`. A logística SHALL aceitar valores monetários −2, −1, 0 e positivos sem gerar valores não finitos nem tratar negativos como ausentes.
2. WHEN os candidatos são avaliados na validação THEN `reports/validacao.csv` SHALL ter seis linhas, uma por configuração. Registrar cortes de treino, n, taxa base, PR-AUC (`average_precision_score`), ROC-AUC, Brier e captura a 10% antes da recalibração. Marcar exatamente um `escolhido` e um `concorrente`, que podem coincidir entre si. A recência nunca é concorrente.
3. WHEN o melhor PR-AUC supera o de um modelo mais simples por menos de 0,005 THEN system SHALL escolher o mais simples.
4. WHEN o escolhido tem algum decil de validação com desvio absoluto entre observado e previsto > 0,05 THEN system SHALL ajustar o calibrador sigmoide exclusivamente na validação e gravar `recalibrado = true`. Nos demais casos gravar `false`. Desvios no teste são publicados conforme AD-008 com limitações e jamais disparam ajuste ou troca de modelo.
5. WHEN `treinar` termina THEN system SHALL salvar modelos e `models/manifest_modelos.json` com contexto completo, `versao_modelagem` e versões efetivas das etapas anteriores. Gravar a impressão na linha escolhida de `validacao.csv`. O treino lê a proveniência registrada no banco. Mudança em código de carga ou construção exige refazer a primeira etapa afetada.
6. WHEN `treinar` roda duas vezes com os mesmos dados THEN `validacao.csv` SHALL ser idêntico.

**Independent Test**: Base sintética com sinal conhecido (alvo depende da recência e de um valor): o boosting ou a logística supera a recência na validação, e a escolha segue a regra. Inspecionar as linhas recebidas no ajuste dos candidatos e dos transformadores; trocar somente os alvos da validação deve preservar os modelos-base e suas previsões em um X fixo. A escolha e o calibrador podem mudar. Os quatro pares de parâmetros do boosting devem ser distintos, e o pipeline da logística deve passar com valores monetários negativos.

---

### P1: Avaliação única no teste com IC ⭐ MVP

**User Story**: Como gestor, quero o desempenho no período nunca visto, com intervalo de confiança para a diferença contra a regra atual.

**Why P1**: RF09 e o principal critério de aceite do PRD.

**Acceptance Criteria**:

1. WHEN `avaliar-teste` roda sem registro THEN system SHALL validar versões das etapas, base, modelos e manifesto e, antes de ler o teste, gravar de forma durável a entrada com data, commit, contexto, impressão e referências dos três modelos na validação. Somente no sucesso completar a entrada com métricas de teste e sha256 de `metricas_teste.csv`. Uma entrada incompleta só pode ser retomada com o mesmo contexto. O registro permanece fora das saídas temporárias de `all`.
2. WHEN o contexto difere da última entrada THEN system SHALL sair com código 1 antes de ler ou pontuar o teste, a menos que receba `--nova-avaliacao`, que acrescenta uma entrada. Com o mesmo contexto e sem essa opção, SHALL conferir primeiro as métricas de validação contra a referência e depois as do teste, com `atol=1e-4`, `rtol=0`, chaves/contagens idênticas e ausências nas mesmas posições; uma repetição concluída SHALL manter o registro intacto. Divergência SHALL sair com código 1 e preservar registro e relatórios anteriores. `--nova-avaliacao` autoriza explicitamente uma nova entrada, mesmo para o mesmo contexto. Incompatibilidade em `carga`, `base` ou modelagem SHALL exigir respectivamente `carregar`, `variaveis` ou `treinar` antes de ler o teste, mesmo com essa opção.
3. WHEN as métricas são calculadas THEN `reports/metricas_teste.csv` SHALL ter, para recência, logística e o boosting escolhido, PR-AUC, ROC-AUC e Brier com IC de 95% do bootstrap pareado.
4. WHEN as diferenças são calculadas THEN `reports/diferencas_teste.csv` SHALL trazer para cada métrica os três pares fixos logística − recência, boosting de referência − recência e boosting de referência − logística. Incluir diferença, IC, `ic_exclui_zero`, reamostragens válidas e `principal` verdadeiro só no par concorrente − recência. Mesmo com vitória da recência não há autocomparação.
5. WHEN o mesmo modelo é avaliado duas vezes THEN os CSVs SHALL ser idênticos.
6. WHEN a avaliação passa nas verificações THEN system SHALL completar a linha de teste em `populacao_cortes.csv` conforme ALV-03. Não publicar taxas antes da verificação, nem preencher campos suprimidos. Falha preserva o CSV anterior.

**Independent Test**: Escores idênticos para dois modelos dão diferença 0 com IC [0; 0]; um escore perfeito contra um aleatório dá IC da diferença acima de zero. Revisar só os dados do teste, ou só um modelo de comparação, deve bloquear a repetição sem autorização mesmo que escolhido e métricas de validação permaneçam iguais. Variação numérica dentro da tolerância não muda a identidade nem o registro; fora dela exige uma nova avaliação explícita.

---

### P1: Captura, lift e calibração ⭐ MVP

**User Story**: Como analista de CRM, quero saber quantos dos que vão parar eu alcanço contatando 5%, 10%, 20% ou 30% da base, e se a probabilidade pode ser lida como chance real.

**Why P1**: RF10; é a tradução do resultado em decisão (objetivo 4 do PRD).

**Acceptance Criteria**:

1. WHEN `capture_at_k` recebe y = [1, 1, 0, 0, 1, 0, 0, 0, 0, 0], escores em que os dois maiores são os dois primeiros positivos e k = 0,2 THEN SHALL devolver n = 2, captura 0,6667, precisão 1,0 e lift 3,3333.
2. WHEN há empate de escore na fronteira do top-k THEN a ordem SHALL ser pelo bucket do código crescente, e o resultado SHALL ser o mesmo em execuções repetidas.
3. WHEN `avaliar-teste` roda THEN `reports/captura.csv` SHALL ter, por modelo e k ∈ {5%, 10%, 20%, 30%}: n contatados, positivos capturados, captura, precisão, lift e teto (min(1, n ÷ positivos)).
4. WHEN `calibration_table` roda THEN SHALL devolver 10 bins com o mesmo número de linhas (±1), cada um com n, probabilidade média, taxa observada e diferença. `reports/calibracao.csv` SHALL trazer os bins por modelo e o Brier geral. No CSV, marcar `suprimido` e omitir as métricas de decis com menos de 100 investidores. O cálculo interno e a decisão prévia de calibração na validação permanecem independentes dessa supressão.
5. WHEN `needs_recalibration` recebe uma tabela com algum \|diferença\| > 0,05 THEN SHALL devolver verdadeiro; caso contrário, falso.

**Independent Test**: Casos conhecidos dos AC1 e AC5; probabilidades perfeitamente calibradas por construção dão diferença próxima de zero em todos os bins.

---

### P2: Estabilidade no tempo

**User Story**: Como avaliador, quero ver o desempenho em cada corte, para saber se o modelo se mantém quando os juros e os títulos mudam.

**Why P2**: RF11 é Importante no PRD.

**Acceptance Criteria**:

1. WHEN `treinar` roda THEN `reports/estabilidade.csv` SHALL percorrer `CORTES` até a validação. No primeiro treino registrar apenas recência com Brier vazio. Nos demais, treinar com os cortes de treino anteriores e registrar uma linha por modelo distinto entre escolhido e recência, com n, taxa base, PR-AUC, ROC-AUC, Brier e captura a 10%. Usar o calendário vigente.
2. WHEN `avaliar-teste` roda THEN system SHALL inserir ou substituir as linhas do teste por `(corte, modelo)` com a mesma regra de modelos distintos, reaproveitando a pontuação única.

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
5. WHEN numa dimensão de 1 a 99 investidores do corte ficam sem taxa publicada, por supressão ou por falta de valor, THEN `positivos` SHALL ficar vazio em todos os grupos dela e as taxas, inclusive PR-AUC e recall, SHALL sair com 3 casas (AD-014). `diferenca` SHALL ser a dos dois valores arredondados, e `relevante` SHALL usar os valores exatos. WHEN os valores a publicar e os totais do corte limitam os positivos desses investidores, quantos deles estão no top 20% global ou a soma das probabilidades previstas deles a menos que o intervalo de 0 ao número deles THEN as taxas SHALL sair com 2 casas e, se ainda limitarem, SHALL ficar vazias. Com 0 ou com 100 ou mais investidores sem taxa, nada muda.

**Independent Test**: Fixture com um grupo pequeno (suprimido) e um grupo em que o escore é ruído (sinalizado como relevante).

---

## Implicit-Requirement Dimensions Sweep

| Dimension | Coverage |
| --------- | -------- |
| Input validation & bounds | `checar_colunas` antes de treinar; probabilidades em [0, 1]; k em (0, 1] (MOD-01, AVA-05) |
| Failure / partial-failure states | Treino publica modelos e manifesto juntos. Avaliação registra antes da leitura e só promove relatórios após verificação. Em `all` também aguarda as figuras e a publicação do conjunto da feature 04 |
| Idempotency / retry / duplicate handling | Sementes fixas; mesmo modelo dá os mesmos CSVs (MOD-06, AVA-04) |
| Auth boundaries & rate limits | N/A: execução local |
| Concurrency / ordering | N/A: execução sequencial |
| Data lifecycle / expiry | `models/` local e fora do git; `reports/` só com agregados (AD-008) |
| Observability | Logs com tempo por etapa; todos os números em CSV |
| External-dependency failure | N/A: não há chamada externa |
| State-transition integrity | Registro do teste: "não avaliado" → "entrada incompleta (contexto C)" → "avaliado (contexto C)"; contexto diferente ou nova referência só com `--nova-avaliacao` (AVA-01) |

---

## Edge Cases

- WHEN uma reamostragem do bootstrap não tem positivo THEN SHALL ser descartada para a métrica indefinida e contada em `n_boot_validos`.
- WHEN um grupo da auditoria só tem negativos THEN PR-AUC SHALL ficar vazio.
- WHEN `ceil(k × N)` passa de N THEN system SHALL contatar N.
- WHEN a validação tem desvio máximo de 0,04 e o teste de 0,08 THEN manter o modelo sem calibrador, publicar 0,08 e discutir o desvio no README.
- WHEN `models/` não existe ao rodar `avaliar-teste` THEN system SHALL sair com código 1 pedindo `treinar`.
- O corte de teste SHALL ter pelo menos 1.000 investidores. Abaixo disso um decil suprimido da calibração pode ser recalculado (AD-014), e abaixo de 100 `captura.csv`, `metricas_teste.csv` e a taxa base de `estabilidade.csv` ainda sairiam. A amostra de 10% tem cerca de 250.000, e o código não confere esse mínimo.
- WHEN `teste_registro.json` foi apagado THEN a execução seguinte SHALL contar como `primeira`, mesmo com saídas de um teste anterior na pasta. O git só mostra que ele foi apagado se já estava versionado, por isso o registro entra num commit logo após a avaliação real.

---

## Requirement Traceability

| Requirement ID | Story | PRD | Phase | Status |
| -------------- | ----- | --- | ----- | ------ |
| MOD-01 | P1: Treinar (AC1) | RF08 | Execute | Verified com dados sintéticos; falta a T12 |
| MOD-02 | P1: Treinar (AC2) | RF08 | Execute | Verified com dados sintéticos; falta a T12 |
| MOD-03 | P1: Treinar (AC3) | RF08 | Execute | Verified com dados sintéticos; falta a T12 |
| MOD-04 | P1: Treinar (AC4) | RF10, critério de calibração | Execute | Verified com dados sintéticos; falta a T12 |
| MOD-05 | P1: Treinar (AC5) | RNF06 | Execute | Verified com dados sintéticos; falta a T12 |
| MOD-06 | P1: Treinar (AC6) | RNF01 | Execute | Verified com dados sintéticos; falta a T12 |
| AVA-01 | P1: Teste (AC1, AC2, AC6) | RF09 | Execute | Verified com dados sintéticos; falta a T12 |
| AVA-02 | P1: Teste (AC3) | RF09 | Execute | Verified com dados sintéticos; falta a T12 |
| AVA-03 | P1: Teste (AC4) | RF09, critério de PR-AUC | Execute | Verified com dados sintéticos; falta a T12 |
| AVA-04 | P1: Teste (AC5) | RNF01 | Execute | Verified com dados sintéticos; falta a T12 |
| AVA-05 | P1: Captura (AC1, AC2) | RF10 | Execute | Verified com dados sintéticos; falta a T12 |
| AVA-06 | P1: Captura (AC3) | RF10, critério de captura | Execute | Verified com dados sintéticos; falta a T12 |
| AVA-07 | P1: Captura (AC4) | RF10, critério de calibração | Execute | Verified com dados sintéticos; falta a T12 |
| AVA-08 | P1: Captura (AC5) | RF10 | Execute | Verified com dados sintéticos; falta a T12 |
| EST-01 | P2: Estabilidade (AC1) | RF11, critério por corte | Execute | Verified com dados sintéticos; falta a T12 |
| EST-02 | P2: Estabilidade (AC2) | RF11 | Execute | Verified com dados sintéticos; falta a T12 |
| AUD-01 | P2: Importância (AC1) | RF12 | Execute | Verified com dados sintéticos; falta a T12 |
| AUD-02 | P2: Auditoria (AC2, AC3, AC5) | RF12, critério de auditoria | Execute | Verified com dados sintéticos; falta a T12 |
| AUD-03 | P2: Auditoria (AC4) | RF12, RNF03 | Execute | Verified com dados sintéticos; falta a T12 |

**Coverage:** 19 total, 19 mapped to tasks, 0 unmapped.

---

## Success Criteria

- [ ] `diferencas_teste.csv` contém nove linhas (três pares × três métricas) e identifica a diferença principal de PR-AUC do concorrente contra a recência com IC de 95%.
- [ ] Captura com 10% e 20% e o lift publicados para os três modelos.
- [ ] A decisão de recalibrar segue apenas a validação. Publicar os desvios do teste por decil elegível e discutir os acima de 0,05, inclusive quando a validação dispensou ajuste.
- [ ] `estabilidade.csv` contém os cinco cortes sem repetir `(corte, modelo)` e a população do teste foi completada conforme AD-008.
- [ ] `auditoria.csv` com os grupos relevantes sinalizados.
- [ ] A primeira avaliação produz uma entrada completa em `teste_registro.json`. Reprodução preserva a entrada. Avaliações adicionais exigem autorização explícita e documentação.
