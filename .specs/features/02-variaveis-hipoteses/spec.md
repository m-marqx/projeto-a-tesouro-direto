# 02 — Variáveis e hipóteses: cortes, alvo, variáveis em SQL, teste de hipótese e Kaplan-Meier — Specification

**Status**: Implemented (2026-12-23)
**PRD**: Projeto A (RF03, RF04, RF05, RF06, RF07, RNF03; critério de aceite "teste automatizado contra vazamento passando no CI")
**Scope**: Complex (o vazamento mora aqui; três variáveis do PRD precisam de regra própria por causa da janela de 2023)

## Problem Statement

O alvo e as variáveis por corte são onde o vazamento se esconde. Três armadilhas ficam fora da vista no PRD:

- o cadastro é uma foto do dia da extração;
- a base carregada começa em 2023, o que censura "tempo desde a primeira compra", "tipo do primeiro título" e "valor a vencer";
- vencimentos não aparecem como operações.

A análise exploratória (teste por canal e Kaplan-Meier) também precisa de definições exatas e só pode usar o período de treino.

## Goals

- [x] `python -m projeto_a variaveis` grava a tabela `base_modelo` (uma linha por corte e investidor, nos 5 cortes de AD-004) e `reports/populacao_cortes.csv`.
- [x] O teste de invariância por truncamento passa no CI.
- [x] `python -m projeto_a hipoteses` grava `reports/hipotese_canal.csv`, `reports/km_sobrevivencia.csv` e `reports/km_logrank.csv`.

## Out of Scope

| Feature | Reason |
| ------- | ------ |
| Modelos, métricas e auditoria | Feature 03 |
| Janelas de alvo de 3 e 12 meses | Feature 05 (RF13) |
| Figuras e README | Feature 04 (as figuras saem dos CSVs desta feature) |
| Idade como variável do modelo | Questão em aberto do PRD; premissa: só auditoria |
| Efeito causal de campanha | Não objetivo do PRD |

---

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --------------------- | -------------- | --------- | ---------- |
| Janela do alvo | 6 meses | Questão em aberto do PRD; 3 e 12 meses ficam para o RF13 | n |
| Idade no modelo | Não; só auditoria | Questão em aberto do PRD. A idade do cadastro é da data da extração (AD-006) | n |
| Frequência | Número de datas distintas com compra na janela | Uma compra pode virar várias linhas no mesmo dia (visto nos dados de 2026) | n |
| Tempo de casa | `dias_desde_adesao` = corte − menor data de adesão ≤ corte, no lugar de "tempo desde a primeira compra" | Com operações só desde 2023, o tempo desde a primeira compra fica censurado e muda de escala entre cortes. A adesão é data de evento, filtrada pelo corte (AD-006) | n |
| Número de instituições | Linhas do código no cadastro com adesão ≤ corte | A contagem bruta é da data da extração e vazaria contas abertas depois do corte | n |
| Linha de perfil (UF e profissão) | Linha de menor data de adesão entre as com adesão ≤ corte (`NULL` se não houver); empate pela menor UF e depois pela menor profissão | Determinístico; UF e profissão são tratadas como estáveis no PRD; o filtro pelo corte mantém válido o teste de vazamento | n |
| Valor a vencer | Soma, por (título, vencimento) com vencimento em (corte, fim do alvo], de max(0, valor comprado − valor de `V` e `R`) em J_m, com o mesmo m em todos os cortes. m é o maior inteiro entre 12 e 17 cujo início inclusivo esteja coberto em todos os cortes | Com cobertura desde 2023-01-01, m = 12 no calendário padrão e m = 13 com os cortes um mês à frente. Sem 12 meses completos, a construção para. Posições mais antigas ficam de fora (limitação do README) | y |
| Famílias de título | `selic`, `prefixado`, `ipca`, `ntnb1`, `outros` (feature 01) | Nomes mudam entre anos | n |
| Canal no RF06 | Canal predominante = mais operações (todos os tipos) no histórico de 12 meses; empate = `misto`, fora do teste e contado | O mesmo investidor usa os dois canais | n |
| Corte do RF06 | Teste principal no último corte com papel `treino` em `CORTES` (2024-12-31 no padrão), uma linha por investidor; os demais cortes de treino entram como robustez | Nenhuma data fixa fora do calendário; dentro de um corte as observações são independentes | y |
| Estatística do RF06 | Diferença homebroker − site em p.p.; IC de Wald não combinado; z com proporção combinada; p bilateral; h de Cohen | Mesma interface do projeto-a-reclamacoes (AD-009) | n |
| Coorte do Kaplan-Meier | Pessoas físicas da amostra com primeira adesão (todas as linhas) ≥ `inicio_cobertura` da carga e primeira compra entre esse início e o último corte de treino de `CORTES` | O "primeiro título" só é de fato o primeiro para quem entrou depois do início da base | y |
| Tempo e evento do Kaplan-Meier | Dias da primeira compra até a próxima compra em data posterior e ≤ corte de validação de `CORTES`; sem tal compra, censura nessa data | Usa só o período cujos alvos são de treino; no calendário padrão, compras depois de 2025-06-30 não viram eventos | y |
| Grupos do Kaplan-Meier | Família da primeira compra. Mais de uma família no dia vira `multiplos`. Famílias com menos de 100 investidores formam `outros`. Verificar novamente o tamanho após essa união | AD-008 se aplica ao grupo final | n |
| Códigos sem cadastro | Fora da `base_modelo`. Taxa por corte sujeita ao mínimo de 100 e, no teste, à conclusão da avaliação | Mede o viés de modelar só códigos ligados | n |
| Data da extração (para a idade da auditoria) | Maior data de adesão do cadastro | Derivada dos próprios dados | n |
| Faixas etárias da auditoria | <25, 25–34, 35–44, 45–59, ≥60, `ignorada` | Grupos com tamanho útil para a auditoria | n |

**Open questions:** none — all resolved or logged above.

---

## User Stories

### P1: Calendário de cortes ⭐ MVP

**User Story**: Como analista, quero as datas de cada corte e de cada janela calculadas num lugar só, para que SQL, testes e README usem as mesmas datas.

**Why P1**: RF03; a separação treino, validação e teste depende disso (AD-004).

**Acceptance Criteria**:

1. WHEN `cortes.CORTES` é lido com `CORTE_TESTE = 2025-12-31` THEN system SHALL devolver exatamente as 5 linhas da tabela de AD-004 (corte, papel, início do histórico e fim do alvo). Outros cortes de teste SHALL gerar a grade correspondente pela mesma função.
2. WHEN `fim_do_mes(date(2024, 11, 30), 6)` é chamado THEN system SHALL devolver `2025-05-31`; `fim_do_mes(date(2024, 5, 31), -3)` SHALL devolver `2024-02-29`; `fim_do_mes(date(2025, 5, 31), -17)` SHALL devolver `2023-12-31`.
3. WHEN `variaveis` roda THEN a tabela `cortes` SHALL conter as mesmas datas de `cortes.CORTES`, incluindo os inícios das janelas de 3, 6 e 12 meses e `inicio_vencimentos`, calculado com `meses_historico_vencimentos = m` comum a todos os cortes. O início inclusivo de J_m e de J_12 SHALL ser ≥ `inicio_cobertura` registrado na carga, sem inferir cobertura pela menor operação da amostra.
4. WHEN `CORTE_TESTE` muda para 2026-01-31 com cobertura desde 2023-01-01 THEN todos os cortes SHALL avançar um mês, mantendo a grade semestral, e m SHALL ser 13 em todos eles. O primeiro `inicio_vencimentos` SHALL ser 2022-12-31 (exclusive); no padrão, m SHALL ser 12 e o primeiro início também 2022-12-31.
5. WHEN faltar histórico para J_12, o maior `fim_alvo` superar `fim_cobertura` da carga ou faltar um dos extremos THEN `variaveis` SHALL parar antes de invalidar a base ou recriar tabelas, com `CoberturaInsuficiente` citando os limites disponíveis e necessários. O período ausente não pode ser preenchido com zero ou interpretado como abandono.

**Independent Test** — Reusar a carga com cobertura de 2023-01-01 a 2026-06-30. O calendário padrão passa com m = 12. Mudar apenas o corte de teste para 2026-01-31 exige dados até 2026-07-31 e falha sem escrita. Com cobertura suficiente, m = 13. Testar também início insuficiente para J_12.

---

### P1: População e alvo ⭐ MVP

**User Story**: Como analista de CRM, quero saber, em cada corte, quem comprou no último ano e quem parou de comprar nos seis meses seguintes.

**Why P1**: RF03 define o problema.

**Acceptance Criteria**:

1. WHEN a população de um corte c é montada THEN system SHALL incluir cada código com classe `pf` em `entidades` e pelo menos uma compra (`CODIGO_COMPRA`) no histórico de 12 meses de c, uma vez.
2. WHEN o alvo é calculado THEN `alvo` SHALL ser 1 se o código não tem compra em (c, fim do alvo de c] e 0 caso contrário. Uma compra exatamente no fim do alvo conta como compra.
3. WHEN `variaveis` termina THEN `reports/populacao_cortes.csv` SHALL trazer corte, papel, tamanho da população e contagens de excluídos (`pj` e sem cadastro). Em treino e validação incluir abandonos e taxa dos elegíveis e taxa dos sem cadastro, com AD-008 aplicada a cada grupo. Grupos de menos de 100 investidores ficam sem métricas e com indicação de supressão.
4. WHEN o papel é `teste` THEN `variaveis` SHALL deixar vazios todos os campos derivados do alvo, inclusive para sem cadastro, com `estado_alvo = pendente`. Somente `avaliar-teste` (AVA-01) poderá completar essa linha com `estado_alvo = avaliado`, após a verificação do registro e das referências, mantendo AD-008. Antes disso, logs, notebooks e Handoff também não podem revelar tais agregados.

**Independent Test**: Fixture com 6 investidores desenhados para cada caso (compra no corte, compra no dia seguinte, compra no fim do alvo, compra um dia depois do fim do alvo, sem cadastro, `pj`), com resultado esperado escrito à mão.

---

### P1: Variáveis de comportamento em SQL ⭐ MVP

**User Story**: Como analista, quero as variáveis de comportamento de cada corte calculadas em SQL só com o passado, para treinar o modelo sem vazamento.

**Why P1**: RF04.

**Acceptance Criteria**:

1. WHEN as variáveis de um corte c são calculadas THEN system SHALL produzir exatamente as colunas abaixo, em que J_k é a janela (`fim_do_mes(c, −k)`, c], compra é `CODIGO_COMPRA` e saída é `V` ou `R`:

   | Coluna | Definição |
   | --- | --- |
   | `dias_desde_ultima_compra` | c − data da última compra em J_12 |
   | `n_dias_compra_3m`, `_6m`, `_12m` | Datas distintas com compra em J_3, J_6, J_12 |
   | `valor_compras_3m`, `_6m`, `_12m` | Soma de `valor_operacao` das compras em J_3, J_6, J_12 |
   | `n_tipos_titulo_12m` | `tipo_titulo` distintos comprados em J_12 |
   | `part_selic_12m`, `part_prefixado_12m`, `part_ipca_12m`, `part_ntnb1_12m`, `part_outros_12m` | Soma de `max(valor_operacao, 0)` das compras da família em J_12 dividida pela mesma soma de todas as famílias. Sem valor positivo, as cinco participações são 0 |
   | `n_dias_saida_12m` | Datas distintas com saída em J_12 |
   | `valor_saidas_12m` | Soma de `valor_operacao` das saídas em J_12 |
   | `prop_homebroker_12m` | Operações (todos os tipos) com canal `H` em J_12 ÷ operações em J_12 |
   | `valor_a_vencer_6m` | Σ por (`tipo_titulo`, `vencimento`) com vencimento em (c, fim do alvo] de max(0, compras − saídas em valor) em J_m, usando `inicio_vencimentos` e o m comum definido em COR-03 |

2. WHEN um investidor não tem compra em J_3 ou J_6 THEN as contagens e os valores dessas janelas SHALL ser 0, não `NULL`.
3. WHEN os valores são somados THEN system SHALL usar `valor_operacao`, nunca `valor_titulo`. Apenas as participações usam a parte positiva de cada compra. As demais somas preservam os sinais e `valor_a_vencer_6m` mantém o piso por título. Compras zero ou negativas continuam contando para população, alvo e frequência.

**Independent Test**: Fixture de 3 investidores com operações escritas à mão e cada coluna esperada calculada à mão.

---

### P1: Perfil, relacionamento e auditoria ⭐ MVP

**User Story**: Como analista, quero UF, profissão e tempo de casa como variáveis, e gênero, idade e região separados para a auditoria.

**Why P1**: RF05.

**Acceptance Criteria**:

1. WHEN o perfil é calculado para c THEN `uf` e `profissao` SHALL vir da linha de menor data de adesão do código entre as com adesão ≤ c (empate: menor UF, depois menor profissão), e SHALL ser `NULL` se não houver essa linha. `uf` SHALL ser `EX` quando o país não é `BRASIL` e `NULL` quando vazia.
2. WHEN o relacionamento é calculado para c THEN `dias_desde_adesao` SHALL ser c − menor adesão entre as linhas com adesão ≤ c (`NULL` se não houver), e `n_instituicoes` SHALL ser o número dessas linhas.
3. WHEN a auditoria é calculada para c THEN a tabela `auditoria_cortes` SHALL ter gênero (`M`, `F` ou `NULL`), faixa etária no corte (idade da extração − anos completos entre c e a data da extração) e região (Norte, Nordeste, Centro-Oeste, Sudeste, Sul, Exterior, Ignorada).
4. WHEN `base_modelo` é gravada THEN ela SHALL ter uma linha por (corte, código), as 21 variáveis de `variaveis.FEATURES` (as 17 de comportamento do VAR-01, `dias_desde_adesao`, `n_instituicoes`, `uf` e `profissao`), `papel` e `alvo`, e SHALL NOT ter nenhuma coluna da auditoria.
5. WHEN a construção começa THEN system SHALL exigir carga válida, `versao_carga` compatível e cobertura suficiente antes de invalidar `metadados_pipeline['base']`. Somente no sucesso SHALL gravar a cópia dos metadados da carga, todas as datas dos cortes, m, `CODIGO_COMPRA`, `FEATURES` em ordem e `versao_base` efetivamente usada (AD-010). Hipóteses, treino e avaliação SHALL validar toda a cadeia antes de consumir tabelas. Uma versão ausente ou divergente exige refazer a primeira etapa afetada.

**Independent Test**: Fixture com um código de três instituições (uma aberta depois do corte), um estrangeiro e uma idade `NULL`.

---

### P1: Teste contra vazamento ⭐ MVP

**User Story**: Como avaliador, quero uma prova automática de que nenhuma variável usa o futuro, para confiar no resultado.

**Why P1**: RNF03 e critério de aceite do PRD.

**Acceptance Criteria**:

1. WHEN, para cada corte c do fixture, as operações com data > c e as linhas do cadastro com adesão > c são apagadas (com `entidades` mantida) e as variáveis recalculadas THEN todas as colunas de `variaveis.FEATURES` do corte c SHALL ser idênticas às calculadas antes, com `NULL` igual a `NULL`.
2. WHEN o mesmo truncamento é feito THEN o alvo SHALL mudar para 1 em todos os investidores do corte, o controle positivo que prova que o teste enxerga o futuro.
3. WHEN `checar_colunas` recebe uma lista com `situacao_conta`, `operou_12m`, `idade`, `genero`, `estado_civil`, `cidade`, `pais`, `faixa_etaria`, `regiao` ou `alvo` THEN system SHALL levantar `LeakageError` citando a coluna; `variaveis.FEATURES` SHALL passar.
4. WHEN há push THEN o CI SHALL rodar este teste (marcador `integration`).

**Independent Test**: O próprio teste; quebrar de propósito uma janela (`<= c` vira `<= c + 1`) faz o AC1 falhar.

---

### P1: Teste de hipótese por canal ⭐ MVP

**User Story**: Como gestor de produto, quero saber se quem usa o homebroker abandona mais ou menos que quem usa o site, com tamanho de efeito.

**Why P1**: RF06.

**Acceptance Criteria**:

1. WHEN o canal predominante é calculado THEN SHALL ser `homebroker` se há mais operações `H` que `S` no histórico de 12 meses, `site` se há mais `S`, e `misto` se empatam.
2. WHEN `two_proportion_test(30, 100, 20, 100)` é chamado THEN system SHALL devolver diferença 10,00 p.p., z 1,6330, p 0,1025, IC de 95% [−1,92; 21,92] p.p. e h 0,2320 (4 casas de tolerância).
3. WHEN `hipoteses` roda THEN `reports/hipotese_canal.csv` SHALL ter uma linha por corte de treino com n e taxa de cada grupo, contagem de `misto`, diferença, IC, z, p, h e `principal` verdadeiro somente no último treino de `CORTES`. Se `homebroker` ou `site` tiver menos de 100 investidores, ocultar a taxa desse grupo e todas as estatísticas comparativas, com indicação de supressão. Contar no corte os investidores sem taxa publicada: `misto` e canais suprimidos. Se forem de 1 a 99, ocultar também a taxa do outro canal e marcar os dois como suprimidos, porque o total de abandonos do corte permitiria recalcular a deles (AD-014). Se forem 0 ou 100 ou mais, o canal elegível mantém sua taxa. As contagens sempre aparecem.

**Independent Test**: Caso conhecido do AC2 e um fixture com taxas por canal escritas à mão.

---

### P2: Kaplan-Meier por tipo do primeiro título

**User Story**: Como gestor de produto, quero ver quanto tempo os novos investidores levam para comprar de novo, conforme o primeiro título.

**Why P2**: RF07 é Importante no PRD.

**Acceptance Criteria**:

1. WHEN a coorte é montada THEN SHALL conter só pessoas físicas da amostra com primeira adesão ≥ `inicio_cobertura`, sem nenhuma linha de adesão `NULL` (data não informada, AD-013), e primeira compra entre esse início e o último corte de treino de `CORTES`, com grupo, duração e evento conforme as premissas.
2. WHEN um investidor compra duas vezes no mesmo dia da primeira compra e não volta a comprar até o corte de validação de `CORTES` THEN SHALL ser censurado nesse corte, e a segunda linha do mesmo dia SHALL NOT contar como "próxima compra". Compras posteriores à censura SHALL ser ignoradas. A censura é 2025-06-30 no padrão e acompanha o calendário quando ele muda.
3. WHEN `hipoteses` roda THEN `reports/km_sobrevivencia.csv` SHALL trazer por grupo elegível em t ∈ {30, 90, 180, 365} dias a sobrevivência, IC de 95%, número em risco e tamanho do grupo. Se `outros` ainda tiver menos de 100 investidores após a união, marcar o grupo como suprimido, sem publicar pontos ou IC. Excluir grupos suprimidos também do log-rank.
4. WHEN o log-rank é calculado THEN `reports/km_logrank.csv` SHALL trazer estatística, graus de liberdade (grupos elegíveis − 1), p e número de grupos elegíveis. Com o exemplo da documentação do lifelines (durações 5, 3, 9, 8, 7, 4, 4, 3, 2, 5, 6, 7; eventos 1, 1, 1, 1, 1, 1, 0, 0, 1, 1, 1, 0; grupos 0, 0, 0, 0, 1, 1, 1, 1, 1, 2, 2, 2), `logrank` SHALL devolver estatística 1,0800, p 0,5827 e 2 graus de liberdade.

**Independent Test**: Coorte sintética com curva calculável à mão (4 investidores, eventos em 3, 5, 8 e 9 dias: S(4) = 0,75, com IC de 95% [0,1279; 0,9605] pela fórmula exponencial de Greenwood) e o exemplo do lifelines.

---

### P2: Narrativa em notebooks

**User Story**: Como recrutador, quero ler a exploração e o Kaplan-Meier num notebook curto, com os números saindo dos CSVs.

**Why P2**: O PRD usa Jupyter para a narrativa; o README (feature 04) é a entrega principal.

**Acceptance Criteria**:

1. WHEN `notebooks/01_exploracao.ipynb` e `notebooks/02_kaplan_meier.ipynb` rodam do início ao fim THEN SHALL ler somente os CSVs publicados, respeitar campos pendentes e grupos suprimidos, sem reconstruir métricas protegidas ou exibir linhas individuais.

---

## Implicit-Requirement Dimensions Sweep

| Dimension | Coverage |
| --------- | -------- |
| Input validation & bounds | Validar início e fim de cobertura em todo calendário (COR-03). Frações em [0, 1], soma das participações 1 apenas se houver valor positivo (VAR-01) |
| Failure / partial-failure states | Cada SQL recria a sua tabela numa transação; falha mantém a versão anterior daquela tabela, mas a base fica sem metadados válidos até a reconstrução completa |
| Idempotency / retry / duplicate handling | `variaveis` e `hipoteses` recriam tudo a partir de `operacoes` e `investidores`; rodar duas vezes dá o mesmo resultado (VAR-05) |
| Auth boundaries & rate limits | N/A: banco local, sem usuários |
| Concurrency / ordering | N/A: execução sequencial; a ordem dos SQL é fixa em `variaveis.construir` |
| Data lifecycle / expiry | Tabelas derivadas recriadas a cada execução; nada em nível de investidor sai do banco (AD-008) |
| Observability | Log por SQL com tempo e linhas; `reports/populacao_cortes.csv` |
| External-dependency failure | N/A: não há chamada externa nesta feature |
| State-transition integrity | A entrada `base` só é publicada após todas as tabelas prontas e vincula a base à carga e ao calendário efetivos |

---

## Edge Cases

- WHEN a última compra cai exatamente no corte THEN `dias_desde_ultima_compra` SHALL ser 0.
- WHEN o investidor só tem operações `R` ou `D` no histórico THEN SHALL ficar fora da população (não comprou).
- WHEN as saídas de um (título, vencimento) superam as compras em J_m THEN a contribuição para `valor_a_vencer_6m` SHALL ser 0, nunca negativa.
- WHEN um código só tem linhas de cadastro com adesão depois do corte ou `NULL` (data não informada, AD-013) THEN `dias_desde_adesao`, `uf` e `profissao` SHALL ser `NULL` e `n_instituicoes` SHALL ser 0.
- WHEN o canal predominante é `misto` para todos THEN o teste SHALL gravar a linha com n = 0 nos grupos e estatísticas `NULL`, sem erro.
- WHEN um grupo do Kaplan-Meier fica vazio depois de juntar os raros THEN SHALL ser omitido do CSV.
- WHEN restam menos de 2 grupos elegíveis THEN `km_logrank.csv` SHALL indicar o número elegível, com estatística, graus de liberdade e p vazios. Se todos forem suprimidos, o CSV de sobrevivência continua legível.

---

## Requirement Traceability

| Requirement ID | Story | PRD | Phase | Status |
| -------------- | ----- | --- | ----- | ------ |
| COR-01 | P1: Calendário (AC1, AC4) | RF03 | Execute | Verified |
| COR-02 | P1: Calendário (AC2) | RF03 | Execute | Verified |
| COR-03 | P1: Calendário (AC3, AC5) | RF03 | Execute | Verified |
| ALV-01 | P1: População e alvo (AC1) | RF03 | Execute | Verified |
| ALV-02 | P1: População e alvo (AC2) | RF03 | Execute | Verified |
| ALV-03 | P1: População e alvo (AC3, AC4) | RF03, risco de ligação | Execute | Verified |
| VAR-01 | P1: Comportamento (AC1, AC2) | RF04 | Execute | Verified |
| VAR-02 | P1: Comportamento (AC1, linha `valor_a_vencer_6m`) | RF04 | Execute | Verified |
| VAR-03 | P1: Comportamento (AC3) | RF04 | Execute | Verified |
| VAR-04 | P1: Perfil (AC1, AC2) | RF05 | Execute | Verified |
| VAR-05 | P1: Perfil (AC3, AC4, AC5) | RF05, RNF01 | Execute | Verified |
| VAZ-01 | P1: Vazamento (AC1) | RNF03 | Execute | Verified |
| VAZ-02 | P1: Vazamento (AC2) | RNF03 | Execute | Verified |
| VAZ-03 | P1: Vazamento (AC3) | RNF03 | Execute | Verified |
| VAZ-04 | P1: Vazamento (AC4) | RNF03, critério de aceite | Execute | Verified |
| HIP-01 | P1: Canal (AC1) | RF06 | Execute | Verified |
| HIP-02 | P1: Canal (AC2) | RF06 | Execute | Verified |
| HIP-03 | P1: Canal (AC3) | RF06 | Execute | Verified, com a regra do resto (AD-014) conferida pelo Verifier da feature 03 em 2026-12-23 |
| HIP-04 | P2: Kaplan-Meier (AC1, AC2) | RF07 | Execute | Verified |
| HIP-05 | P2: Kaplan-Meier (AC3) | RF07 | Execute | Verified |
| HIP-06 | P2: Kaplan-Meier (AC4) | RF07 | Execute | Verified |
| HIP-07 | P2: Notebooks (AC1) | Stack do PRD | Execute | Verified |

**Coverage:** 22 total, 22 mapped to tasks, 0 unmapped.

---

## Success Criteria

- [x] `base_modelo` com os 5 cortes, sem coluna proibida, recriada de forma idêntica numa segunda execução.
- [x] Teste de vazamento verde no CI, com o controle positivo.
- [x] `reports/hipotese_canal.csv`, `reports/km_sobrevivencia.csv` e `reports/km_logrank.csv` gerados com os dados reais.
- [x] Taxas de elegíveis e sem cadastro respeitam o mínimo de 100 investidores. A linha de teste sai pendente e apenas a feature 03 pode completá-la.
