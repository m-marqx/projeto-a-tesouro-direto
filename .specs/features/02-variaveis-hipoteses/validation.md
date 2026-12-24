# 02 — Variáveis e hipóteses — Validation

**Veredito (rodada 3, T1 a T14)**: ✅ PASS com uma decisão em aberto. Os números reais publicados conferem com um recálculo independente. A lacuna 1 (HIP-03 e AD-008) **não está corrigida**: espera a decisão do usuário. Ela não ocorre nos dados reais de hoje. Restam lacunas Minor nos notebooks e no Handoff.

> **Nota de 2026-12-23**: a lacuna 1 foi fechada depois deste relatório. O usuário decidiu proteger o resto (AD-014), e `comparar_canais` passou a ocultar as taxas dos dois canais quando de 1 a 99 investidores do corte ficam sem taxa. As sondas A (99, 100, 0) e B (300, 200, 40) são casos de `test_canal_ou_resto_pequeno_suprime_taxas_e_comparacao`. Os três CSVs de `hipoteses`, refeitos com a base real, saíram idênticos aos versionados. O texto abaixo é o da época.

> **Nota de 2026-12-23**: as datas de corte e os valores de m deste arquivo seguem o primeiro calendário, com teste em 2026-05-31. O calendário atual está em AD-004 (`.specs/STATE.md`). O texto abaixo é o da época.

**Date**: 2026-12-23
**Spec**: `.specs/features/02-variaveis-hipoteses/spec.md`
**Diff range**: rodada 1 `2bc6ee0..e36fec6`; rodada 2 `e36fec6..cfd45f7`; rodada 3 `801866d`, `681486e`, `4a58fbc` e os documentos de fechamento ainda sem commit (branch `feat/02-variaveis-hipoteses`)
**Verifier**: sub-agente independente (autor ≠ verificador)
**Método**: mutações e sondas em clones descartáveis, só com dados sintéticos em schema temporário. Nas rodadas 1 e 2 o banco real não foi consultado. Na rodada 3 houve só leitura, sem nenhuma conta com o alvo de teste. `carregar`, `variaveis`, `hipoteses` e `baixar` nunca foram rodados pelo Verifier.

---

## Rodada 3 (T13, T14, R1 e fechamento)

**ACs**: 27 de 29 aprovados, 1 com lacuna de precisão (Calendário AC3) e 1 aberto por decisão (Canal AC3). **Gate**: CI verde em `4a58fbc` com ruff e todos os testes; ruff limpo também no clone. **Sensor**: 6 de 6 mortas.

| Item | Situação | Evidência |
| ---- | -------- | --------- |
| R1 | ✅ Fechada | 140a, 140h, 140i e 123k morrem em `PER`, no teste do empate com 12 códigos por caso; 140b e 123h continuam mortos |
| T13 | ✅ Done | Ver "Dados reais" |
| T14, HIP-07 | ✅ Done, com N1 e N2 | Os dois notebooks rodam do início ao fim numa cópia com só os quatro CSVs, e os textos gerados são iguais aos versionados. A exploração descarta validação e teste logo após a leitura e não mostra nenhum dos dois |
| Lacuna 1 | ⏳ Aberta | Decisão do usuário. O 797 foi confirmado no banco (`misto`, 2024-05-31), e os três grupos de cada treino somam a população, então não ocorre hoje |

### Dados reais

- **Corte 2025-05-31, com SQL próprio direto de `operacoes` e `entidades`**: 220.840, 8.141 e 1.209 investidores por canal; taxas 0,6629 e 0,5193; 151.448 abandonos em 230.190; sem cadastro 0,5173 em 7.926; 12 `pj`. Tudo igual aos CSVs.
- **Kaplan-Meier, com fórmula própria**: a coorte tem 103.971 investidores e os 5 grupos têm os tamanhos publicados. Sobrevivência, IC e número em risco de `ntnb1` e `ipca` são iguais nos quatro prazos.
- **Supressão**: todos os grupos com taxa têm 100 investidores ou mais.
- **Alvo de teste**: a linha de 2026-05-31 está `pendente`, com os três campos do alvo vazios. O log e o Handoff só trazem contagens de população desse corte.
- **Cadastro**: 6.842.508 linhas, todas `BRASIL`, 27 UFs, nenhum campo vazio em país, UF ou profissão; `EX` e `Exterior` vazios. Os 7 nomes de título aparecem nos quatro anos.
- **P do log-rank**: sai `0.0` por limite do ponto flutuante. O notebook escreve "menor que 0,001", o que está correto; quem ler só o CSV pode entender zero exato.

### Lacunas novas, todas Minor

| # | Lacuna | Onde |
| - | ------ | ---- |
| N1 | Com um só grupo elegível, ou nenhum, o notebook do Kaplan-Meier para com `ValueError`: exige dois grupos mais rápidos e pelo menos um prazo. Os CSVs preveem esses casos. Com `outros` suprimido e três grupos elegíveis ele funciona | `notebooks/02_kaplan_meier.ipynb`, células 3 e 4 |
| N2 | Títulos e frases fixos. Com o site suprimido no corte principal, a tabela e o texto dizem "suprimido", mas o gráfico continua com "Quem usa o homebroker abandona mais, nos três cortes", que afirma o sentido de uma comparação suprimida. A barra some sem aviso. O mesmo vale para "Compradores sem cadastro abandonam menos" | `notebooks/01_exploracao.ipynb`, células 5 e 7 |
| N3 | O Handoff diz que alterar `cortes.py` obriga a refazer `carregar`. Não obriga: o arquivo só entra em `versao_base`, então basta `variaveis`. Vale para `qualidade.py` | `.specs/STATE.md`, "Next step"; `src/projeto_a/versoes.py:10-11` |
| N4 | `spec.md` marca HIP-03 como `Verified` sem citar a decisão em aberto, que só aparece no Handoff | `.specs/features/02-variaveis-hipoteses/spec.md`, rastreabilidade |

**Nota do autor (depois da rodada 3)**: N1 a N4 corrigidas. O autor executou os dois notebooks com cópias dos CSVs com três, um e nenhum grupo elegível no Kaplan-Meier e com o site suprimido em um corte e em todos: rodam até o fim, sem afirmar a comparação suprimida. O Verifier não conferiu estas correções.

Os números dos textos e do Handoff conferem com os CSVs, e a interpretação estatística está correta: sem afirmação causal, tamanho de efeito acima do p, dependência entre cortes declarada e censura a partir de cerca de 180 dias (o menor acompanhamento é de 183).

**Não verificado na rodada 3**: a segunda execução com os mesmos hashes, porque refazê-la exigiria rodar os comandos. Os tempos e códigos de saída foram conferidos só no log.

---

## Rodada 2 (`cfd45f7`)

**ACs**: 25 de 28 aprovados, 2 com lacuna de precisão (Calendário AC3, Perfil AC3) e 1 aberto por decisão (Canal AC3). **Gate**: 306 passed, 0 failed, 0 skipped, ruff limpo; CI verde em `cfd45f7`. **Asserções**: nenhuma foi enfraquecida; as alteradas ficaram mais específicas.

| Lacuna | Situação | Evidência |
| ------ | -------- | --------- |
| 1 | ⏳ Aberta, espera decisão do usuário | O código não mudou. O autor informou que o menor grupo real nos cortes de treino tem 797 investidores (`misto`, 2024-05-31, amostra de 10%), então ela não ocorre hoje; o Verifier não conferiu esse número. O tamanho cai com a amostra: com `--pct 1` o mesmo grupo teria cerca de 80 |
| 2 | ✅ Fechada | `VEN:102-106`; 122f e 122g mortos |
| 3 | ✅ Fechada | `BAS:121-126`; 130b e 130d mortos |
| 4 | ✅ Fechada | `POP:224-248`; 111b, 111d, 111f, 111g e 111h mortos |
| 5 | ✅ Fechada | `tests/unit/test_versoes.py:76-103`; X01 a X04 mortos |
| 6 | ✅ Fechada | `HIP:326-328` com `abs=0`; H11 morto |
| 7 | ✅ Fechada | `HIP:331-340`; H10 morto |
| 8 | ⚠️ Parcial | A regra da menor adesão tem teste (140b morto). O desempate não: 140a sobrevive. Ver R1 |
| 9 | ✅ Fechada | V03, V17, V18 e V20 mortos. V14 sobrevive, sem ação: `POP:251-262` pega a gravação direta no destino (V14b) e a sobra do `.part` (V14c). Só não distingue trocar de copiar no último passo |
| 10 | Minor, mantida | Só ocorre com metadado alterado. Basta a spec dizer que m vem de `ANOS_OPERACOES` |
| 11 | Minor, mantida | Só ocorre ao editar `CORTE_TESTE` para 2025-11-30 ou antes |
| 12 | Minor, mantida | Na T13, versionar os CSVs só se os comandos saírem com código 0 |
| 13 | ✅ Fechada | País vazio tratado como `NULL` em `sql/123:16` e regra em `design.md`; 123f, 123g e 123h mortos. O autor informou que o cadastro real tem um só país e nenhum campo vazio em país, UF ou profissão |

**Nova lacuna R1 (Minor, só teste): desempates do cadastro.**
- `PER:119` diz que o empate não depende da ordem das linhas, mas o teste não exercita as duas ordens. `sql/020` regrava o cadastro na ordem do `linha_md5`, e `empate1` e `empate2` chegam ao banco na mesma ordem (sonda).
- Gênero e idade variam juntos no fixture, então tirar só um deles do `ORDER BY` passa (140h, 140i).
- A regra nova do `design.md`, vazios por último, não tem teste para a profissão (123k).
- O SQL está certo: as sondas com 12 códigos por caso passam no original e matam os quatro mutantes.
- **Correção**: usar cerca de 12 códigos por caso, variar um campo por vez e acrescentar um empate com profissão vazia.

**Nota do autor (depois da rodada 2)**: R1 corrigida em `801866d`, com 12 códigos por caso e um campo por vez. O autor repetiu 140a, 140h, 140i e 123k: os quatro morrem. O Verifier ainda não conferiu esta correção; fica para a rodada da T13 e T14.

**Sensor da rodada 2**: 41 mutações, 36 mortas.

| Grupo | Mortas | Sobreviventes |
| ----- | ------ | ------------- |
| 25 sobreviventes da rodada 1 | 23 | V14 (sem ação), 140a (R1) |
| 16 novas nas linhas alteradas | 13 | 123k, 140h, 140i (R1) |

As 16 novas: 111j e 111k (um dia além do alvo e do corte), 123i a 123l (país vazio, país invertido e profissão vazia no empate), 140h a 140j (desempate), V14b e V14c, V18b e V18c (ordem por corte e por byte), X05 e X06 (faixa de SQL larga demais), H13 (constante no lugar do início da carga).

**Títulos renomeados**: o autor informou que os 7 nomes aparecem em todos os anos de 2023 a 2026. A dúvida da rodada 1 deixa de valer.

---

## Rodada 1 (`e36fec6`)

O que segue é a evidência da rodada 1, com os números de linha daquele commit.

**Veredito (rodada 1, T1 a T12)**: ❌ FAIL. O SQL e a estatística calculam o que a spec define: um oráculo independente não achou divergência. Falta corrigir uma falha de privacidade (a taxa de um canal suprimido pode ser recalculada com os CSVs publicados) e fechar 25 mutantes que os testes não pegam. T13, T14 e HIP-07 estão pendentes e não contam como lacuna.

Nas tabelas: `COR` = `tests/unit/test_cortes.py`, `CDB` = `tests/integration/test_cortes_db.py`, `POP` = `tests/integration/test_populacao_alvo.py`, `RFV` = `tests/integration/test_rfv.py`, `DIV` = `tests/integration/test_diversidade_saidas_canal.py`, `VEN` = `tests/integration/test_vencimentos.py`, `PER` = `tests/integration/test_perfil_auditoria.py`, `BAS` = `tests/integration/test_base_modelo.py`, `VAZ` = `tests/integration/test_vazamento.py`, `COL` = `tests/unit/test_checar_colunas.py`, `HIP` = `tests/integration/test_hipoteses.py`, `EST` = `tests/unit/test_estatistica.py`, `SOB` = `tests/unit/test_sobrevivencia.py`, `QUA` = `tests/integration/test_qualidade.py`. Códigos como `122f` são mutantes, listados em "Discrimination Sensor".

---

## Lacunas em ordem de gravidade

| # | Gravidade | Lacuna | Onde |
| - | --------- | ------ | ---- |
| 1 | Major (comportamento) | **Taxa suprimida reconstruível.** `populacao_cortes.csv` publica o total de abandonos do corte e `hipotese_canal.csv` publica a taxa do canal elegível e os três tamanhos. A diferença devolve os abandonos do grupo pequeno. Sonda A: homebroker 99 (suprimido), site 100, misto 0 → 50 − 0,2 × 100 = 30 abandonos em 99. Sonda B: canais com 300 e 200 e `misto` com 40 → 25 em 40, sem nenhum aviso de supressão. Contraria "não reconstruir resultados suprimidos" (AD-008) | `src/projeto_a/hipoteses.py:62-77`, `src/projeto_a/variaveis.py:232-233` |
| 2 | Major (teste) | **Valor a vencer sem teste da chave de agrupamento.** Agrupar só por vencimento, ou por família, passa em todos os testes: em `VEN:91-103`, 50 + 7 dá 57 dos dois jeitos. Uma saída de um título passaria a abater outro | `sql/122_vencimentos.sql:16`; `122f`, `122g` |
| 3 | Major (teste) | **Troca de colunas em `base_modelo` não é detectada.** Trocar 3m por 6m nas contagens ou nos valores passa: em `BAS:118-119` as janelas têm o mesmo valor. O modelo treinaria com colunas trocadas | `sql/130_base_modelo.sql:7-8`; `130b`, `130d` |
| 4 | Major (teste) | **Taxa dos sem cadastro sem testes de fronteira.** Passam: compra no fim do alvo contada como abandono, compra em cima do início do histórico incluída, venda no lugar de compra e código contado uma vez por operação, o que também burla o mínimo de 100 | `sql/111_compradores_fora.sql:8-20`; `111b`, `111d`, `111f`, `111g`, `111h` |
| 5 | Major (teste) | **Composição de `versao_base` sem teste.** Tirar `cortes.py`, `variaveis.py`, `sql/100` ou `sql/140` do hash passa: só `sql/120` é alterado nos testes. Uma base antiga seria aceita depois de mudar um deles (AD-010) | `src/projeto_a/versoes.py:11`; `X01` a `X04` |
| 6 | Minor (teste) | **P-valor pequeno sem teste efetivo.** `pytest.approx(..., rel=1e-3)` mantém a tolerância absoluta de 1e-12, e o valor esperado é da ordem de 1e-16. Arredondar o p para 0 passa | `HIP:326`; `H11` |
| 7 | Minor (teste) | Nenhum teste prova que a coorte usa o `inicio_cobertura` da carga: trocar por data fixa em `rodar` passa | `src/projeto_a/hipoteses.py:125`; `H10` |
| 8 | Minor (spec e teste) | A spec não diz de que linha do cadastro vêm gênero e idade. O design diz (menor adesão, valor informado primeiro), mas nada testa: inverter a ordem ou tirar o desempate passa | `sql/140_auditoria.sql:19`; `140a`, `140b` |
| 9 | Minor (teste) | Guardas sem teste: carga trocada durante a construção (`V03`), só `entidades` vazia (`V17`), gravação atômica do CSV (`V14`), ordem de `ler_base` (`V18`) e chave primária das tabelas (`V20`) | `src/projeto_a/variaveis.py:145`, `:135`, `:199`, `:179`, `:107` |
| 10 | Minor | O m vem da constante `ANOS_OPERACOES`, não do início registrado na carga. Com a carga começando em 2023-01-02, a spec daria m = 16; o código para e exige 2023-01-01. Hoje os dois inícios nascem da mesma constante, então o caso só ocorre com metadado alterado | `src/projeto_a/cortes.py:51`, `:91`, `:115` |
| 11 | Minor | Se `CORTE_TESTE` recuar até 2025-11-30 ou antes, `CoberturaInsuficiente` sai na importação: qualquer comando, inclusive `baixar`, termina em traceback e não na linha de erro da CLI | `src/projeto_a/cortes.py:91` |
| 12 | Minor | Falha na reconstrução invalida a base, mas deixa em `reports/` o `populacao_cortes.csv` anterior, sem aviso (sonda). Os três CSVs de `hipoteses` também são trocados um a um | `src/projeto_a/__main__.py:63-64`, `src/projeto_a/hipoteses.py:129-135` |
| 13 | Minor (spec) | País vazio: `NULL` mantém a UF, texto vazio entre aspas vira `EX`, e `Brasil` em outra caixa também vira `EX` (sonda). A spec só fala em "não é `BRASIL`". O empate com UF vazia também não está definido | `sql/123_relacionamento_perfil.sql:16`, `:20`; `123f`, `123g`, `123h` |

**Limite da lacuna 1**: a conta é exata enquanto cada canal publicado tem até cerca de 10 mil investidores, porque a taxa sai com 4 casas. Acima disso ela vira um intervalo. Não foi verificado se algum grupo real fica abaixo de 100.

---

## Task Completion

| Task | Status | Evidência dos itens "Done when" |
| ---- | ------ | ------------------------------- |
| T1 | ✅ Done | Tabela AD-004 `COR:9-15`; `fim_do_mes` `COR:32-34`; recuo com m = 16 `COR:39-47`; m = 17 e primeiro início `COR:19-28`; falta de J_12 `COR:65-68` |
| T2 | ✅ Done | Caso conhecido `EST:11-24`; iguais dão z 0 e p 1 `EST:40`; grupo vazio `EST:46-47` |
| T3 | ✅ Done | S(4), IC e risco `SOB:15-25`; log-rank `SOB:46-50`; raros `SOB:56-58`; um grupo `SOB:64-66` |
| T4 | ✅ Done | Datas `CDB:31-41`; recuo e volta a maio `CDB:51-61`; limites e ausências `CDB:83-86`; janelas da ligação por `CORTES` `QUA:159-166` |
| T5 | ⚠️ Lacuna 4 | Seis investidores `POP:49-54`; 99 e 100 `POP:143-154`; teste oculto no CSV e no log `POP:169-185`. Sem fronteira para os sem cadastro |
| T6 | ✅ Done | `RFV:53-61`, `:65-73`, `:77-85` |
| T7 | ✅ Done | `DIV:59-69`, `:97-101`, `:115-117` |
| T8 | ⚠️ Lacuna 2 | Vencimento `VEN:48-53`; m = 17 e 16 `VEN:84`; piso `VEN:103`. Chave por título sem teste efetivo |
| T9 | ✅ Done | `PER:47-50`, `:57-60`, `:90-99`, `:110-121`, `:127`. Ver lacuna 8 |
| T10 | ⚠️ Lacunas 3 e 5 | Colunas e linhas `BAS:89-99`; proibidas `COL:37-38`; repetição `BAS:150-154`; sem carga `BAS:161-170`; proveniência `BAS:180-198`; falha no meio `BAS:252-258`; SQL alterado `BAS:284-289`; calendário `BAS:329-335`, `:344-345` |
| T11 | ✅ Done | `VAZ:40-45`. A mutação de um dia foi refeita em `120`, `121`, `122` e `123`, uma por vez: as quatro falham |
| T12 | ⚠️ Lacunas 1, 6 e 7 | Canal `HIP:77`, `:82`; cortes `HIP:90-94`, `:269-273`; coorte `HIP:206`, `:233-241`; recuo `HIP:275-278`; 99 e 100 `HIP:128-132`; n = 0 `HIP:140-141`; raros `HIP:340-358`; menos de dois grupos `HIP:383-392` |
| T13, T14 | ✅ Done (rodada 3) | Pendentes na rodada 1; ver a seção da rodada 3 |

Os itens de gate estão cobertos por "Gate Check".

---

## Spec-Anchored Acceptance Criteria

| Criterion | Spec-defined outcome | `file:line` + assertion | Result |
| --------- | -------------------- | ----------------------- | ------ |
| Calendário AC1 (COR-01) | 5 linhas de AD-004 e grade para outro corte | `COR:9-15` `== [...]`; `COR:39-45` | ✅ PASS |
| Calendário AC2 (COR-02) | 2025-05-31; 2024-02-29; 2023-12-31 | `COR:32-34` `fim_do_mes(...) == date(...)` | ✅ PASS |
| Calendário AC3 (COR-03) | Tabela igual a `CORTES`; m comum; início ≥ cobertura da carga | `CDB:31-41`; `CDB:83-86`; `COR:59-61` | ⚠️ Lacuna 10 |
| Calendário AC4 (COR-01) | Recuo de um mês, m = 16, início 2022-12-31 | `COR:39-47`; `BAS:321-324` pela CLI | ✅ PASS |
| Calendário AC5 (COR-03) | `CoberturaInsuficiente` com os limites, sem escrita | `CDB:56-61`; `CDB:83-86`; `BAS:329-335` | ✅ PASS |
| População AC1 (ALV-01) | `pf` com compra em J_12, uma vez | `POP:49-54`; `POP:106-112`; unicidade `POP:30` | ✅ PASS |
| População AC2 (ALV-02) | 1 sem compra em (c, fim]; compra no fim dá 0 | `POP:49-54` `{"fim_do_alvo": 0, "depois_do_alvo": 1, ...}` | ✅ PASS |
| População AC3 (ALV-03) | Contagens, taxas e supressão por grupo | `POP:63-74`; `POP:143-154` | ❌ Lacuna 4 (o código está certo na sonda) |
| População AC4 (ALV-03) | Teste `pendente` e vazio, sem agregado no log | `POP:169-180`; `POP:184` `saidas[0] == saidas[1]` | ✅ PASS |
| Comportamento AC1 (VAR-01, VAR-02) | 17 colunas com as definições da tabela | `RFV:53-61`; `DIV:59-69`; `VEN:48-53`, `:84`, `:103`; `BAS:116-134` | ❌ Lacunas 2 e 3 (o código está certo no oráculo) |
| Comportamento AC2 (VAR-01) | 0, não `NULL` | `RFV:65-73` | ✅ PASS |
| Comportamento AC3 (VAR-03) | `valor_operacao`; sinais preservados | `RFV:58-60`, `:77-85`; `DIV:97-101` | ✅ PASS |
| Perfil AC1 (VAR-04) | Menor adesão ≤ c; empate; `EX`; `NULL` | `PER:47-50`, `:57-58`, `:75-79`, `:90-94` | ⚠️ Lacuna 13 |
| Perfil AC2 (VAR-04) | Dias e número de linhas com adesão ≤ c | `PER:47-50` `dias 366, n 2`; `PER:57-58` | ✅ PASS |
| Perfil AC3 (VAR-05) | Gênero, faixa no corte e região | `PER:95-99`, `:110-121`, `:127`, `:141` | ⚠️ Lacuna 8 |
| Perfil AC4 (VAR-05) | Uma linha por chave, 21 variáveis, sem auditoria | `BAS:89`; `BAS:99` | ✅ PASS |
| Perfil AC5 (VAR-05) | Validar, invalidar, publicar só no sucesso, cadeia AD-010 | `BAS:180-198`, `:215-217`, `:255-258`, `:276`, `:288-289`, `:309-310` | ❌ Lacuna 5 |
| Vazamento AC1 (VAZ-01) | `FEATURES` idênticas após o truncamento | `VAZ:40-42` `assert_frame_equal(..., check_exact=True)` nos 5 cortes | ✅ PASS |
| Vazamento AC2 (VAZ-02) | Alvo 1 para todos | `VAZ:44-45` | ✅ PASS |
| Vazamento AC3 (VAZ-03) | `LeakageError` nas 10 colunas; `FEATURES` passa | `COL:37-38`; `COL:42` | ✅ PASS |
| Vazamento AC4 (VAZ-04) | CI roda o teste | `.github/workflows/ci.yml`, `uv run pytest -q`; `VAZ:12`; execução verde em `e36fec6` | ✅ PASS |
| Canal AC1 (HIP-01) | `homebroker`, `site` ou `misto` | `HIP:77` `== (1, 1, 1)`; `HIP:82` `== (1, 0, 0)` | ✅ PASS |
| Canal AC2 (HIP-02) | 10,00; 1,6330; 0,1025; [−1,92; 21,92]; 0,2320 | `EST:11-24` com `abs=5e-5` | ✅ PASS |
| Canal AC3 (HIP-03) | Linha por treino, `principal`, supressão | `HIP:90-111`, `:128-132`, `:269-273` | ❌ Lacuna 1 |
| KM AC1 (HIP-04) | Coorte `pf`, adesão ≥ início da carga, sem `NULL` | `HIP:206` `set(coorte) == {...}` | ❌ Lacuna 7 (o código está certo) |
| KM AC2 (HIP-04) | Mesmo dia não é evento; censura na validação | `HIP:234` `("selic", 690, 0)`; `HIP:238`; `HIP:275-278` | ✅ PASS |
| KM AC3 (HIP-05) | S, IC, risco e n em 30, 90, 180, 365; supressão | `HIP:303-318`; `HIP:344-357` | ✅ PASS |
| KM AC4 (HIP-06) | 1,0800; 0,5827; 2 graus; só elegíveis | `SOB:46-50`; `HIP:322-326`; `HIP:370` | ❌ Lacuna 6 (o código está certo) |
| Notebooks AC1 (HIP-07) | Rodam lendo só os CSVs, sem valor protegido | Execução com `nbconvert` numa cópia (rodada 3) | ✅ PASS, com N1 e N2 |

**Status**: 19 de 28 ACs no escopo aprovados, 6 com lacuna e 3 com lacuna de precisão da spec. Das 6 lacunas, só a do Canal AC3 é erro de comportamento; as outras 5 são testes que não pegariam a regressão.

---

## Edge Cases

- [x] Última compra no corte dá recência 0: `RFV:54`
- [x] Só `R` ou `D` fica fora da população: `POP:88`, `:106-112`
- [x] Saídas maiores que compras contribuem 0: `VEN:103`
- [x] Adesão só depois do corte ou `NULL`: `PER:57-58`
- [x] Todos `misto`: `HIP:140-141`
- [x] Grupo vazio some do CSV: `SOB:58`, `HIP:392`
- [x] Menos de 2 grupos elegíveis e CSV legível sem grupos: `HIP:383-393`

---

## Oráculo independente

Reimplementação em Python puro, escrita a partir da spec, com 500 investidores sintéticos por semente e datas concentradas nas fronteiras. Foram 4 sementes, duas com teste em 2026-05-31 (m = 17) e duas em 2026-04-30 (m = 16).

- **Conferido sem divergência**: população, alvo, 21 variáveis, auditoria, contagens de `populacao_cortes`, canais e coorte do Kaplan-Meier.
- **Conferido à parte, à mão**: a taxa dos sem cadastro, com 110 códigos nas fronteiras (0,8).
- **Kaplan-Meier e log-rank**: curva que chega a 0, grupo sem eventos e grupos iguais dão resultado finito e IC coerente.
- **Limite**: em empate com UF vazia, país ausente e escolha da linha de gênero e idade, o oráculo repete a escolha do SQL, porque a spec não define a regra.

## Exposição do alvo de teste

Nenhuma encontrada. Em `populacao_cortes.csv` há duas barreiras para cada grupo, no SQL e no Python. Tirar uma não muda a saída; tirar as duas faz `POP:169` falhar. O canal e o Kaplan-Meier param no treino e na validação (`HIP:156`). O alvo de teste existe na tabela local `base_modelo`, como a spec prevê.

---

## Discrimination Sensor

**Profundidade**: completa. 142 mutações simples e 4 combinadas, em `cortes.py`, `estatistica.py`, `sobrevivencia.py`, `variaveis.py`, `hipoteses.py`, `qualidade.py`, `versoes.py`, `__main__.py` e em todos os `sql/1xx`. Os sobreviventes foram repetidos contra todos os testes da feature e contra o oráculo.

**Resultado**: 107 de 142 mortas, 35 sobreviventes. ❌ FAIL

| Arquivo | Injetadas | Mortas | Sobreviventes |
| ------- | --------- | ------ | ------------- |
| `cortes.py` | 12 | 12 | — |
| `estatistica.py` | 5 | 5 | — |
| `sobrevivencia.py` | 5 | 5 | — |
| `variaveis.py` | 21 | 10 | V01, V02, V03, V05, V06, V07, V08, V14, V17, V18, V20 |
| `hipoteses.py` | 12 | 10 | H10, H11 |
| `qualidade.py` | 4 | 4 | — |
| `versoes.py` | 4 | 0 | X01, X02, X03, X04 |
| `__main__.py` | 2 | 2 | — |
| `sql/100` | 3 | 2 | 100c |
| `sql/110` | 8 | 8 | — |
| `sql/111` | 9 | 3 | 111a, 111b, 111d, 111f, 111g, 111h |
| `sql/120` | 8 | 8 | — |
| `sql/121` | 8 | 8 | — |
| `sql/122` | 9 | 7 | 122f, 122g |
| `sql/123` | 8 | 5 | 123f, 123g, 123h |
| `sql/130` | 4 | 2 | 130b, 130d |
| `sql/140` | 7 | 5 | 140a, 140b |
| `sql/150` | 3 | 2 | 150a |
| `sql/160` | 10 | 9 | 160e |

### Sobreviventes que pedem teste (25)

| Mutante | Local | Mudança |
| ------- | ----- | ------- |
| V03 | `variaveis.py:145` | Sem a conferência de carga trocada durante a construção |
| V14 | `variaveis.py:199` | CSV gravado sem troca atômica |
| V17 | `variaveis.py:135` | `AND` → `OR`: aceita `entidades` vazia e publica base sem linhas |
| V18 | `variaveis.py:179` | `ler_base` sem `ORDER BY` |
| V20 | `variaveis.py:107` | Tabelas sem chave primária |
| H10 | `hipoteses.py:125` | Data fixa no lugar do início da carga |
| H11 | `hipoteses.py:48` | P-valor com 4 casas, que zera os pequenos |
| X01, X04 | `versoes.py:11` | `sql/140` ou `sql/100` fora de `versao_base` |
| X02, X03 | `versoes.py:11` | `cortes.py` ou `variaveis.py` fora de `versao_base` |
| 111b, 111d | `sql/111:20`, `:9` | `<=` → `<` no fim do alvo; `>` → `>=` no início do histórico |
| 111f, 111g | `sql/111:19`, `:8` | Sem o filtro de compra no alvo ou no histórico |
| 111h | `sql/111:12` | Sem `GROUP BY`: conta operações, não códigos |
| 122f, 122g | `sql/122:16` | Agrupa só por vencimento, ou por família |
| 123f, 123g | `sql/123:16-17` | Texto vazio não vira `NULL` (só importa se a origem usar aspas) |
| 123h | `sql/123:20` | UF vazia primeiro no empate |
| 130b, 130d | `sql/130:7-8` | Troca 3m e 6m nas contagens ou nos valores |
| 140a, 140b | `sql/140:19` | Sem desempate; adesão mais nova em vez da mais antiga |

O oráculo ou a sonda dirigida mata 111b, 111d, 111f, 111g, 111h, 122f, 122g, 123h, 130b, 130d, 140a e 140b: não são equivalentes.

### Sobreviventes sem ação necessária (10)

| Mutante | Motivo |
| ------- | ------ |
| V05, V06, V07, V08, 111a, 150a | Mascarados por uma segunda barreira que protege o alvo de teste ou o corte de treino. As combinações V05+V06, V07+V08, V07+111a+V08 e H12+150a morrem |
| V01 | Sem `commit` por tabela, a falha desfaz tudo e mantém as versões anteriores, o que também cumpre a spec |
| V02 | Equivalente: a invalidação passa a ser confirmada junto com `cortes`, e a falha desfaz as duas |
| 160e | Equivalente com AD-013: todo código `pj` tem uma adesão `NULL` e já sai pela outra condição |
| 100c | Só remove o `CHECK` de `papel`, defesa que nenhum AC pede |

---

## Code Quality

| Principle | Status |
| --------- | ------ |
| Minimum code | ✅ `completar_populacao_teste` ainda não tem quem a chame, mas está no design para AVA-01 |
| Surgical changes | ✅ |
| No scope creep | ✅ |
| Matches patterns | ✅ |
| Spec-anchored outcome check | ❌ Lacunas 2, 3, 4 e 6 |
| Per-layer Coverage Expectation met | ❌ Lacunas 4 e 5 |
| Every test maps to a spec requirement | ✅ |
| Documented guidelines followed | ✅ RNF03, RNF04, AD-001. Nenhum `SPEC_DEVIATION` no código |

---

## Gate Check

- **Gate command**: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`, com as suítes de unidade e integração rodadas ao mesmo tempo
- **Result**: 290 passed (124 unitários e 166 de integração), 0 failed, 0 skipped; ruff limpo
- **Test count before feature**: 173
- **Test count after feature**: 290
- **Delta**: +117
- **CI**: verde em `e36fec6`

---

## Fix Plans

### Fix 1: Supressão complementar por canal (Major)
- **Root cause**: cada CSV aplica o mínimo de 100 sozinho, e o total publicado em um completa o outro.
- **Fix task**: definir como resíduo os investidores do corte cujo canal não tem taxa publicada, contando `misto`. Com resíduo entre 1 e 99, ocultar também as taxas elegíveis, ou o total daquele corte em `populacao_cortes.csv`. Qualquer das duas opções muda a frase "o grupo elegível mantém sua taxa" ou o ALV-03: **decisão do usuário** antes de implementar.
- **Verify**: teste que tenta a conta com 99, 100 e 0, e com 300, 200 e 40.

### Fix 2: Testes que discriminam (Major)
- **Fix task**: em `VEN`, dar uma saída maior que a compra a um título com o mesmo vencimento de outro da mesma família. Em `BAS`, usar compras em J_3, J_6 e J_12 com valores diferentes. Em `POP`, exercitar as fronteiras, a venda e a compra repetida dos sem cadastro com pelo menos 100 códigos. Em `tests/unit/test_versoes.py`, parametrizar `versao_base` com `cortes.py`, `variaveis.py` e um SQL de cada ponta.
- **Verify**: 122f, 122g, 130b, 130d, 111b, 111d, 111f, 111g, 111h e X01 a X04 mortos.

### Fix 3: Lacunas menores
- **Fix task**: `abs=0` no `approx` de `HIP:326`; coorte com `inicio_cobertura` diferente do padrão; empate de adesão na auditoria; guardas V03, V14, V17, V18 e V20. Registrar na spec a linha de gênero e idade, o país vazio e a origem do m. Decidir se vale tratar a importação com calendário impossível e o CSV antigo após falha.

---

## Requirement Traceability Update

`spec.md` não foi alterada por esta rodada.

| Requirement | Previous Status | New Status |
| ----------- | --------------- | ---------- |
| COR-01, COR-02 | In Tasks | ✅ Verified |
| COR-03 | In Tasks | ⚠️ Verified, precisão da spec (lacuna 10) |
| ALV-01, ALV-02 | In Tasks | ✅ Verified |
| ALV-03 | In Tasks | ❌ Needs Fix (teste) |
| VAR-01, VAR-02 | In Tasks | ❌ Needs Fix (teste) |
| VAR-03 | In Tasks | ✅ Verified |
| VAR-04 | In Tasks | ⚠️ Verified, precisão da spec (lacuna 13) |
| VAR-05 | In Tasks | ❌ Needs Fix (teste) |
| VAZ-01 a VAZ-04 | In Tasks | ✅ Verified |
| HIP-01, HIP-02, HIP-05 | In Tasks | ✅ Verified |
| HIP-03 | In Tasks | ❌ Needs Fix (comportamento) |
| HIP-04, HIP-06 | In Tasks | ❌ Needs Fix (teste) |
| HIP-07 | In Tasks | ✅ Verified (rodada 3) |

---

## Não verificado

- Dados reais: tamanho dos grupos, e portanto se a lacuna 1 ocorre de fato, valores de país e uso de aspas na origem, tempo de execução.
- Nomes de título que mudam entre anos: a spec agrupa por `tipo_titulo`, então o mesmo papel com dois nomes contaria duas vezes em `n_tipos_titulo_12m` e não teria as saídas abatidas. Conferir na T13.
- Notebooks (T14) e os CSVs reais (T13).
