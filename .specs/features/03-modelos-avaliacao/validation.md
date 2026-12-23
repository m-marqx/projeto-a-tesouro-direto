# 03 — Modelos e avaliação — Validation

**Veredito (rodada 1, T1 a T11)**: ❌ FAIL, por testes que não provam o que a spec pede. **Nenhum erro de comportamento que descumpra um critério no tamanho real foi encontrado**; há desvios Minor de fronteira ou de documento (lacunas 10 a 16). O código atual passa nos 13 testes do Verifier que matam os mutantes sobreviventes. Mas 18 defeitos plantados passam pela suíte, e os das lacunas 1 a 4 mudariam a escolha do modelo, o uso do teste, o IC principal ou o sigilo da taxa do teste. A T12 não foi feita e está listada como pendente.

**Fechar antes da T12**: tudo o que mexe em `src/` ou `sql/` muda a impressão (AD-010). Depois da avaliação real, a mesma correção exigiria `--nova-avaliacao`. Correções só em `tests/` não têm esse custo.

**Date**: 2026-12-23
**Spec**: `.specs/features/03-modelos-avaliacao/spec.md`
**Diff range**: `main...HEAD`, com HEAD em `9380239` (branch `feat/03-modelos-avaliacao`); a revisão e as mutações cobriram os 26 arquivos de `76a7558..9380239`, que são a feature 03 e a mudança do AD-014. O resto do diff é das features 01 e 02, já validadas
**Verifier**: sub-agente independente (autor ≠ verificador)
**Método**: mutações em cópias descartáveis, sondas e oráculo com dados inventados. O banco só foi usado pelo pytest, em schema temporário. Nenhum comando `python -m projeto_a` foi rodado contra o banco real e nenhuma tabela real foi lida.

**ACs**: 17 de 24 aprovados e 7 com lacuna de teste; HIP-03 (feature 02) aprovado. **Edge cases**: 5 de 5. **Gate**: 664 passed, 1 skipped, 0 failed, ruff limpo. **Sensor**: 101 mutantes distintos, 82 mortos, 19 sobreviventes (18 pedem teste, 1 equivalente).

Abreviações: `AVL` = `tests/integration/test_avaliar_teste.py`; `TRE` = `tests/integration/test_treinar.py`; `HIP` = `tests/integration/test_hipoteses.py`; `UTR` = `tests/unit/test_treino.py`; `MOD` = `tests/unit/test_modelos.py`; `REG` = `tests/unit/test_registro.py`; `CAP` = `tests/unit/test_avaliacao.py`; `BOO` = `tests/unit/test_avaliacao_bootstrap.py`; `AUD` = `tests/unit/test_avaliacao_auditoria.py`; `VER` = `tests/unit/test_versoes.py`.

---

## Lacunas, por gravidade

### Major: o teste não prova o critério (o código está certo)

| # | Lacuna | Cenário que passaria despercebido | Correção mínima |
| - | ------ | --------------------------------- | --------------- |
| 1 | **MOD-03 dentro de `treinar`** (`treino.py:115-117`). A regra dos 0,005 é testada em `selecionar`, mas não onde ela decide. Trocar as três escolhas pelo PR-AUC máximo passa em tudo (dt12); zerar a tolerância também (dt12b); só no concorrente, idem (vt02). Nos cenários forçados (`UTR:270`, `AVL:234`) o vencedor ganha por 0,09 ou mais | O boosting ganha por 0,001 e vira o escolhido no lugar da recência ou da logística. A avaliação única é gasta com o modelo errado | Teste de `treinar` com PR-AUC forçados, na ordem de `CANDIDATOS`: 0,398; 0,400; 0,3995; 0,402; 0,4021; 0,401. Esperado: recência, concorrente logística e `hgb_ref` `hgb_15_0.05` |
| 2 | **`treinar` não tem prova de que não lê o teste** (`treino.py:240`, MOD-01). O mutante dt07 lê o papel `teste`, escreve a taxa de abandono dele no log e segue; a suíte passa | O alvo do teste aparece antes do registro. É a quebra que a feature existe para impedir | Em `TRE`, com o observador de SQL que `AVL` já tem (`leituras`): a única leitura de `base_modelo` tem `{"papeis": ["treino", "validacao"]}` |
| 3 | **O IC não é conferido com o ranking de cada modelo** (`avaliacao_teste.py:291`, AVA-02 e AVA-03). Com dr40, o bootstrap ordena a recência pela probabilidade isotônica, que tem platôs, e não pelos dias. `AVL:234-278` só exige que o valor fique dentro do IC | O IC da diferença principal, que abre o README, sai de outro escore, e o ponto continua certo | Teste de `comparar_modelos` com probabilidades que empatam e escores que não: `metricas_teste.csv` igual a `resumir(paired_bootstrap(y, escores, probs), ...)` |
| 4 | **O log pode mostrar o alvo do teste** (`avaliacao_teste.py:462`, AVA-01 AC6). `numeros_do_teste` (`AVL:143-158`) ignora textos com menos de 6 caracteres e não inclui o total de abandonos. dr06 (número de abandonos) e dr07 (taxa com 1 casa) passam, inclusive nos testes de falha | Uma execução que falha depois da pontuação deixa a taxa do teste no log antes das verificações | Exigir que o único número nas mensagens de `projeto_a`, fora a impressão, seja o de investidores |

### Minor: testes

| # | Lacuna | Correção mínima |
| - | ------ | --------------- |
| 5 | **Auditoria com recência escolhida e sem calibrador** (`avaliacao_teste.py:468`, AUD-02 AC2). dr08 passa a probabilidade no lugar dos dias. `AVL:234` sempre força o calibrador, que parte dos dias e mantém a ordem deles. Numa sonda, o PR-AUC de um grupo foi de 0,6205 para 0,6116 | Caso com recência escolhida e `needs_recalibration` falso; PR-AUC por gênero igual ao calculado com os dias |
| 6 | **`diferenca` dos valores arredondados** (`avaliacao.py:234`, AC5). va19 arredonda a diferença exata e passa: em `AUD:285-298` as duas contas dão o mesmo. Em valores sorteados elas divergem em 25% dos casos | Taxa 0,3004 e probabilidade 0,3506, com resto pequeno: 0,300, 0,351 e 0,051 |
| 7 | **Frações na logística** (`modelos.py:153`, MOD-01). Tirar uma fração (vm07) ou quase todas (vm08) do `ColumnTransformer` passa. `MOD:158` confere só as constantes | As colunas dos transformadores de `build_logreg` são as 21 de `FEATURES` |
| 8 | **Casos de fronteira**: diferença decimal exata de 0,005 que o ponto flutuante dá como menor (vm02, `modelos.py:193`), como 0,344 e 0,339; diferença exata de 0,0001 que ele dá como maior (dr04, `avaliacao_teste.py:166`), como 0,300013 e 0,300113; reamostra só com positivos (va09, `avaliacao.py:100`) | Um caso para cada |
| 9 | **Supressão da linha `todos`** (`avaliacao_teste.py:75` e `:323`): com corte de 99, dr15 deixa o Brier e dr26 deixa a linha inteira. **Sorteio da importância** (`:365`): dr25 usa as 50.000 primeiras linhas em vez de sorteadas; `AVL:699` só conta. **Contexto** (`treino.py:178-184`, MOD-05): dt06 tira os parâmetros de `calibration_table`, `needs_recalibration` e `group_audit`, que o design manda registrar; `TRE:116-117` só confere as outras duas funções. A identidade continua protegida pelo hash do código | `medir_calibracao` com 99 linhas; em `AVL:699`, linhas usadas diferentes das 50.000 primeiras; em `TRE:116-117`, as cinco funções |

### Minor: comportamento e documentos, a decidir antes da T12

| # | Achado | Situação | Correção mínima |
| - | ------ | -------- | --------------- |
| 10 | **Limite do AD-014 não descrito: a probabilidade média do resto.** `calibracao.csv` publica a `prob_media` de `todos` com 6 casas, e `auditoria.csv`, a de cada grupo com 3. A subtração limita a probabilidade média do grupo escondido. `_proteger_resto` (`avaliacao.py:220-223`) só confere positivos e selecionados | Confirmado com dados sintéticos: ver "Privacidade". É a previsão do modelo, não o que aconteceu com as pessoas. O caso existe na execução real, porque AD-014 informa que a região `Ignorada` do teste tem menos de 100 | Descrever em AD-014, ou incluir uma terceira conta. Decisão do usuário |
| 11 | **Limite da calibração não está escrito.** Um decil escondido só pode ser recalculado por `todos` quando o corte tem menos de 1.000 investidores | Confirmado por conta: com um só decil abaixo de 100, o corte tem 999. Com dois ou mais, só sai a soma deles. Não ocorre no tamanho real | Uma frase em AD-014 ou no design |
| 12 | **Corte de teste inteiro com menos de 100**: `calibracao.csv` e `populacao_cortes.csv` suprimem, mas `captura.csv` e `metricas_teste.csv` publicam; `estabilidade.csv` publica a taxa base (por leitura) | Confirmado com dados sintéticos. Não ocorre no tamanho real | Dizer na spec que o corte de teste tem pelo menos 100, ou recusar antes do registro |
| 13 | **`needs_recalibration` não arredonda** (`avaliacao.py:88-90`), ao contrário de `selecionar`. Desvio exato de 0,05 pode dar verdadeiro | Confirmado: 88 de cerca de 192 pares decimais. Improvável com decis de milhares de pessoas | `round(..., 12)`, como em `selecionar` |
| 14 | **`TargetEncoder` difere do texto**: a spec diz `cv=5`, o código usa `StratifiedKFold` com semente (`modelos.py:147-155`). O código está melhor, e o motivo está no comentário | Por leitura | Atualizar spec e design |
| 15 | **Registro apagado vira "primeira"** mesmo com `metricas_teste.csv` ou população `avaliado` na pasta. A spec permite | Por leitura | Recusar quando há saída do teste sem registro, ou aceitar por escrito |
| 16 | **Sobra de `reports/.avaliar-teste-*`** com métricas do teste se o processo for morto à força (`avaliacao_teste.py:480`). A pasta não está no `.gitignore` | Suspeita, não reproduzida | Uma linha no `.gitignore` |

---

## Task Completion

| Task | Status | Notas |
| ---- | ------ | ----- |
| T1 a T3 | ✅ Done | Lacunas 6 e 8 são de teste |
| T4 | ✅ Done | — |
| T5 | ⚠️ Partial | `selecionar` tem o caso 0,398/0,400/0,402, mas a marcação do concorrente em `treinar` não (lacuna 1); frações (lacuna 7) |
| T6 | ⚠️ Partial | Lacuna 1 |
| T7 | ✅ Done | — |
| T8 | ⚠️ Partial | Lacuna 2 |
| T9 | ⚠️ Partial | Lacunas 3 e 4 |
| T10 | ✅ Done | Lacuna 9 |
| T11 | ⚠️ Partial | Lacuna 5; o sorteio está na 9 |
| T12 | ⏳ Pendente | Fora do escopo. Ver "Pendente da T12" |

---

## Spec-Anchored Acceptance Criteria

✅ aprovado · ❌ o teste não prova uma parte do critério, embora o código a cumpra.

### Treinar

| AC | Resultado definido na spec | Evidência | Situação |
| -- | -------------------------- | --------- | -------- |
| 1 (MOD-01) | Só treino e validação lidos; ajuste só no treino; códigos só no agrupamento; quatro pares; −2, −1, 0 sem não finitos | `UTR:125-158` — só linhas de treino chegam a `fit`, com `len(X) == len(so_treino)`; `UTR:161-203`; `UTR:248-254` — `LeakageError` antes do ajuste; `MOD:78`, `:180`, `:186`; `MOD:243-255` — `get_params`; `TRE:177-236` — cadeia de versões | ❌ Lacunas 2 e 7 |
| 2 (MOD-02) | Seis linhas; um escolhido e um concorrente; recência nunca concorrente; métricas antes da recalibração | `UTR:62-72` — `tabela["modelo"].tolist() == list(CANDIDATOS)` e `concorrente != "recencia"`; `UTR:75-93` — `METRICAS == approx(esperado)`, recalculadas sem calibrador; `TRE:70-93` | ✅ |
| 3 (MOD-03) | Ganho menor que 0,005 → o mais simples | `MOD:266-283` — `selecionar(pr_auc) == esperado`, 8 casos. Em `treinar`, nenhum caso dentro da tolerância | ❌ Lacuna 1 |
| 4 (MOD-04) | Desvio > 0,05 → sigmoide só na validação e `recalibrado = true`; o teste nunca ajusta | `CAP:84-99` — `needs_recalibration(tabela) is esperado`; `UTR:207-245` — `chamadas[0]["X"].index.equals(validacao.index)` e `method == "sigmoid"`; `AVL:492-522` — qualquer `fit` no teste levanta erro | ✅ |
| 5 (MOD-05) | Modelos, manifesto, contexto completo, impressão na linha escolhida, proveniência do banco | `TRE:70-126` — `contexto["pipeline"] == {...}` com as três versões; `TRE:129-148` — modelos salvos repetem `validacao.csv`; `TRE:239-314`; `MOD:361` — a impressão muda com cada campo; `MOD:393-413`; `VER:76-103` | ✅ (contexto na lacuna 9) |
| 6 (MOD-06) | Duas execuções → `validacao.csv` idêntico | `TRE:151-173` — `depois[nome] == antes[nome]`, em bytes; `UTR:257-267` — `assert_frame_equal(..., check_exact=True)` | ✅ |

### Avaliação única no teste

| AC | Resultado definido na spec | Evidência | Situação |
| -- | -------------------------- | --------- | -------- |
| 1 (AVA-01) | Entrada durável antes da leitura; completa só no sucesso; retomada só com o mesmo contexto | `AVL:178-230` — `json.loads(leituras[0].registro)` com `(None, None)` nos campos do teste; `REG:108-133`, `:137-151` — `fsync` e troca atômica; `AVL:886-956`, `:959-1040` | ✅ |
| 2 (AVA-01) | Contexto diferente → código 1 sem ler; `atol=1e-4`, `rtol=0`; `--nova-avaliacao` acrescenta; versões antigas pedem a etapa | `AVL:742-774` — 0,0001 passa e 0,0002 falha, na validação e no teste; `AVL:777-856`, `:1100-1215`; `REG:61-77`, `:84-105`, `:167-241`, `:293` | ✅ (fronteira na lacuna 8) |
| 3 (AVA-02) | Três modelos × três métricas com IC de 95% pareado | `AVL:234-260`; `BOO:73-96` | ❌ Lacuna 3 |
| 4 (AVA-03) | Três pares fixos por métrica, IC, `ic_exclui_zero`, `principal` só em concorrente − recência | `AVL:262-278`; `REG:253-290`; `BOO:13-50` | ❌ Lacuna 3: o IC. Pares e marcas estão provados |
| 5 (AVA-04) | Repetir → CSVs idênticos | `AVL:727-737` — `foto(saida_avaliada) == antes`, em bytes, e o registro sem regravar; `BOO:99-107` | ✅ |
| 6 (AVA-01) | População completada só no sucesso; nenhuma taxa antes; falha preserva | `AVL:526-564` — `estado_alvo` de `pendente` a `avaliado`, `outras == antes[:-1]`; `AVL:931-939` — arquivos intactos na falha. A busca por números no log é a parte fraca | ❌ Lacuna 4: só o log |

### Captura e calibração

| AC | Resultado definido na spec | Evidência | Situação |
| -- | -------------------------- | --------- | -------- |
| 1 (AVA-05) | n 2; 0,6667; 1,0; 3,3333 | `CAP:10-29` — os sete valores com `abs=5e-5` | ✅ |
| 2 (AVA-05) | Empate pelo bucket crescente | `CAP:32-41` — `positivos_capturados == [1]` nas duas ordens de entrada; `AVL:375-391` — todos empatados, na ordem do bucket | ✅ |
| 3 (AVA-06) | 3 modelos × 4 k, com teto | `AVL:338-372` — captura, precisão, lift e teto recalculados com 6 casas | ✅ |
| 4 (AVA-07) | 10 faixas ±1; Brier geral; decil < 100 suprimido | `CAP:65-80` — `tabela["n"].tolist() == tamanhos`; `AVL:394-420` — taxas e Brier recalculados; `AVL:434-455` — decil de 99 vazio, os de 100 publicados e o cálculo interno inteiro | ✅ (linha `todos` na lacuna 9) |
| 5 (AVA-08) | Verdadeiro só com desvio > 0,05 | `CAP:84-99` — 0,05 é falso e 0,0501 é verdadeiro | ✅ |

### Estabilidade, importância e auditoria

| AC | Resultado definido na spec | Evidência | Situação |
| -- | -------------------------- | --------- | -------- |
| Estabilidade 1 (EST-01) | Todos os cortes até a validação, só com treinos anteriores | `UTR:294-336` — chaves `== esperado`, Brier vazio só na primeira, `args["X"].index.equals(anteriores.index)`; `UTR:357-366` — só o corte invertido cai | ✅ |
| Estabilidade 2 (EST-02) | Linhas do teste por `(corte, modelo)`, sem repetir | `AVL:458-489` — `linha[metrica] == metricas[modelo, metrica]` e `len(chaves) == len(set(chaves))`; `AVL:727-737` | ✅ |
| Importância 1 (AUD-01) | 21 variáveis em ordem decrescente | `AVL:661-673` — `len(linhas) == 21` e `quedas == sorted(quedas, reverse=True)`; `AVL:676-696` — `importances.shape == (21, 5)` | ✅ (sorteio na lacuna 9) |
| Auditoria 2 (AUD-02) | Colunas por gênero, idade e região, com o top 20% global | `AVL:570-617` — cada taxa `== approx(taxas, abs=1e-6)`, recalculada por grupo; `AUD:55-115` | ❌ Lacuna 5: só a recência sem calibrador |
| Auditoria 3 (AUD-02) | n < 100 → só o nome; < 20 positivos → só contagens | `AUD:28-35` — linha do grupo de 99 toda vazia; `AUD:38-52` — 15 e 19 positivos sem métricas, 20 com; `AVL:619-630` | ✅ |
| Auditoria 4 (AUD-03) | Junção só depois da pontuação; nada disso no modelo | `AVL:633-658` — `colunas == list(FEATURES)` em toda chamada, com pelo menos três antes da consulta; `AVL:1218-1229` | ✅ |
| Auditoria 5 (AUD-02, AD-014) | Resto de 1 a 99: sem positivos, 3 casas, depois 2, depois vazio; `diferenca` dos arredondados; `relevante` do exato | `AUD:188-282` — o ataque por subtração refeito não estreita positivos nem selecionados; `AUD:271` — limites de 1 e 99; `AUD:301-314` — `taxa_base == round(..., 2)` e a dimensão sem resto não muda | ❌ Lacuna 6: só a `diferenca` |

### HIP-03, feature 02 (mudança do AD-014)

| Resultado definido na spec | Evidência | Situação |
| -------------------------- | --------- | -------- |
| Resto de 1 a 99 oculta as duas taxas e a comparação; 0 ou ≥ 100 mantém o canal elegível; as contagens ficam; vale por corte | `HIP:134-150` — `(taxa_homebroker, taxa_site) == taxas`, em 11 casos: resto 0 com um canal vazio (0/100 e 100/0) mantém a taxa, resto 100 também, e resto de 1, 40 ou 99 oculta as duas; `HIP:87` — resto 0 com os dois canais e a comparação completa; `HIP:153-182` — misto de 100, só um corte e todos mistos | ✅ dh01 a dh05 mortos |

A suposição de que o canal real não muda (menor `misto` acima de 700) vem de AD-014 e da nota da feature 02; não foi conferida no banco.

---

## Edge Cases

- [x] Reamostra sem positivo descartada e contada: `BOO:53-70` — `n_boot_validos` igual ao número de sorteios com positivo
- [x] Grupo só com negativos → PR-AUC vazio: `AUD:38-52` — métricas de `so_negativos` todas vazias
- [x] `ceil(k × N) > N` → contata N: `CAP:44-49` — `n_contatados == [2, 7]`. O `ceil` em ponto flutuante confere com a conta exata para os quatro k e todo N até 1.000.000
- [x] 0,04 na validação e 0,08 no teste → sem novo ajuste: `AVL:492-522` — `diferenca == [-0.08] * 11`, com `fit` proibido
- [x] `models/` ausente → código 1 pedindo `treinar`: `AVL:1100-1116` — código 1, `leituras == []`, com cada arquivo faltando. A pasta inteira ausente segue o mesmo caminho, conferido só por leitura

---

## Oráculo independente

Reimplementação própria, sem usar o código do projeto, de PR-AUC com empates, ROC-AUC, Brier, bootstrap pareado com percentis, diferenças, captura com empates, faixas de calibração, isotônica e auditoria. `selecionar` foi comparado por força bruta em 20.000 casos. **Nenhuma divergência.**

## Privacidade (AD-008 e AD-014)

- **Os dois limites declarados são honestos.** O cruzamento de taxas, recall e `captura.csv` foi refeito em 25 execuções por tamanho: sem estreitamento com 250 mil investidores; com 80 mil, o pior intervalo ficou com 66% da largura; com 30 mil, 40%. AD-014 só cita 250 mil e 80 mil. Uma amostra de 1% teria cerca de 25 mil.
- **Há um terceiro limite, não descrito (lacuna 10).** Dimensões publicadas em que a probabilidade média do resto ficou limitada, e a menor largura restante:

| Investidores | Resto 1–19 | Resto 20–79 | Resto 80–99 |
| ------------ | ---------- | ----------- | ----------- |
| 250 mil | 0% | 1,0% (56%) | 4,8% (43%) |
| 80 mil | 0,2% | 4,9% (40%) | 0,0% |
| 30 mil | 3,1% | 0,8% | 2,8% |

- **O tamanho de um único grupo suprimido sai por subtração dos `n`.** AD-014 mantém as contagens, mas não diz isso. É tamanho, não resultado.
- **Mensagens e logs**: nenhuma mensagem lida cita investidor ou número calculado com o alvo do teste. Falta o teste que garanta isso (lacuna 4).

---

## Discrimination Sensor

Cada mutante numa cópia descartável, com os testes do módulo e os de integração que passam por ele. 101 distintos, 82 mortos.

| Módulo | Injetados | Mortos | Sobreviventes |
| ------ | --------- | ------ | ------------- |
| `avaliacao.py` | 32 | 30 | va09, va19 |
| `modelos.py` | 9 | 6 | vm02, vm07, vm08 |
| `treino.py` | 14 | 9 | vt02, dt06, dt07, dt12, dt12b |
| `avaliacao_teste.py` | 35 | 26 | dr04, dr05, dr06, dr07, dr08, dr15, dr25, dr26, dr40 |
| `variaveis.py`, `hipoteses.py`, `versoes.py`, `__main__.py` | 11 | 11 | — |

| Sobrevivente | Local | Mudança |
| ------------ | ----- | ------- |
| dt12, dt12b, vt02 | `treino.py:115-117` | PR-AUC máximo nas três escolhas; tolerância quase zero; máximo só no concorrente |
| dt07 | `treino.py:240` | Lê o teste e escreve a taxa no log |
| dr40 | `avaliacao_teste.py:291` | Bootstrap ordena pela probabilidade |
| dr06, dr07 | `avaliacao_teste.py:462` | Abandonos, ou taxa com 1 casa, no log |
| dr08 | `avaliacao_teste.py:468` | Auditoria ordena pela probabilidade |
| va19 | `avaliacao.py:234` | `diferenca` arredondada do valor exato |
| vm07, vm08 | `modelos.py:153` | Logística sem parte das frações |
| vm02, dr04, va09 | `modelos.py:193`, `avaliacao_teste.py:166`, `avaliacao.py:100` | Fronteiras da lacuna 8 |
| dr15, dr26, dr25, dt06 | `avaliacao_teste.py:75`, `:323`, `:365`; `treino.py:178-184` | Lacuna 9 |

**Não são equivalentes**: 13 testes escritos pelo Verifier, fora do repositório, passam no código atual e matam os 18.

**Alcance**: os 19 sobreviventes foram rodados com os 14 arquivos de teste que citam treino, modelos ou avaliação. Os outros 20 não tocam esses módulos.

**Equivalente (1)**: dr05 torna a tolerância relativa só acima de 1, e nenhuma métrica do registro passa de 1. A versão relativa em todo valor, dr05b, morre.

---

## Gate Check

- **Comandos**: `ruff check .`, `ruff format --check .` e `pytest -q` com os 34 arquivos de teste, cada um em uma só parte
- **Result**: 664 passed, 1 skipped, 0 failed; ruff limpo
- **Skip justificado**: `AUD:192-193`, um único investidor não se divide entre "suprimido" e "sem valor"
- **Asserções**: nenhuma enfraquecida. O teste de canal trocado em `HIP` ficou mais específico, e `test_cli.py` só deixou de esperar "não implementado" dos comandos novos
- **Depois do gate**: `reports/` só com os 5 CSVs versionados; sem `models/` e sem `teste_registro.json`

## Code Quality

| Principle | Status |
| --------- | ------ |
| Minimum code, surgical changes, no scope creep | ✅ |
| Matches patterns | ✅ |
| Spec-anchored outcome check | ❌ Lacunas 1 a 6 |
| Per-layer Coverage Expectation met | ❌ Lacuna 1 |
| Every test maps to a spec requirement | ✅ |
| Documented guidelines followed | ✅ RNF03, RNF04, AD-001. Lacuna 14 é desvio sem registro na spec |

---

## Tamanho real (cerca de 600 mil, 240 mil e 250 mil linhas)

Nada lido sugere falha ou horas de execução. O ensaio da T12 deve confirmar.

| Passo | Estimativa | Base |
| ----- | ---------- | ---- |
| Bootstrap de 1.000 | 4 min | Medido: 0,24 s por reamostragem, com 250 mil linhas inventadas |
| Auditoria, captura e calibração | menos de 1 s | Medido, idem |
| Importância | 1 a 2 min | Leitura |
| `ler_base` do treino | pico de 1,5 a 2 GB de memória | Leitura |
| Ajuste dos modelos | minutos por modelo | Leitura |

No ensaio, rodar `treinar` duas vezes e comparar `validacao.csv`: a repetição idêntica só foi provada com a base sintética.

---

## Fix Plans

### Fix 1: Testes das decisões centrais (Major, lacunas 1 a 4)
- **Root cause**: as funções têm bons testes isolados, mas a ligação entre elas é testada com valores em que o certo e o errado dão o mesmo resultado.
- **Fix task**: os quatro testes da tabela. Só `tests/` muda.
- **Verify**: dt12, dt12b, vt02, dt07, dr40, dr06 e dr07 mortos.

### Fix 2: Testes menores (Minor, lacunas 5 a 9)
- **Verify**: dr08, va19, vm07, vm08, vm02, dr04, va09, dr15, dr26, dr25 e dt06 mortos.

### Fix 3: Decisões antes da T12 (Minor, lacunas 10 a 16)
- **Fix task**: o usuário decide a 10. As demais são uma linha de código ou de documento cada. As que mexem em `src/` precisam entrar antes da avaliação real.

---

## Requirement Traceability Update

`spec.md` não foi alterada por esta rodada.

| Requirement | Previous Status | New Status |
| ----------- | --------------- | ---------- |
| MOD-01, MOD-03 | In Tasks | ❌ Needs Fix (teste) |
| MOD-02, MOD-04, MOD-05, MOD-06 | In Tasks | ✅ Verified |
| AVA-01, AVA-02, AVA-03 | In Tasks | ❌ Needs Fix (teste) |
| AVA-04 a AVA-08 | In Tasks | ✅ Verified |
| EST-01, EST-02 | In Tasks | ✅ Verified |
| AUD-01, AUD-03 | In Tasks | ✅ Verified |
| AUD-02 | In Tasks | ❌ Needs Fix (teste) |
| HIP-03 (feature 02) | Verified, à espera desta rodada | ✅ Verified |

---

## Pendente da T12

Não são falhas. Os seis critérios de sucesso da spec dependem da execução real:

- `diferencas_teste.csv` com nove linhas e a diferença principal com IC.
- Captura e lift publicados com 10% e 20%.
- Desvios por decil do teste publicados, com discussão dos acima de 0,05.
- `estabilidade.csv` com os cinco cortes e a população do teste completada.
- `auditoria.csv` com os grupos relevantes.
- Uma entrada completa em `teste_registro.json`.

Também: ids e decisão de recalibração no Handoff antes do teste, notebook de resultados, tempos e memória.

## Suspeitas e observações, sem ação pedida

- Publicar 2 casas numa dimensão revela que 3 casas falharam na conferência. Não foi medido se isso ajuda a deduzir o resto.
- Com a amostra de 10% há só 1.000 buckets, então restam empates depois do escore e do bucket. Eles seguem a ordem de código de `ler_base`: o resultado é determinístico, mas a spec não cita esse terceiro critério.

## Não verificado

- Dados reais: valores, tamanhos de grupo e tempo de execução.
- Queda de energia ou morte forçada do processo entre a gravação do registro e a publicação. A ordem e o `fsync` foram conferidos por teste.
- O que o PR-AUC por grupo revela sobre o resto; AD-014 também declara que não analisou.
- CI: não foi consultado.
