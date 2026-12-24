# 03 — Modelos e avaliação — Validation

**Veredito (rodada 4, T1 a T12)**: ✅ PASS. A T12 está provada pelos arquivos versionados: a escolha foi registrada antes do teste, o registro tem uma única entrada completa e os seis critérios de sucesso são atendidos. Nenhum dos ataques testados estreita o grupo escondido na auditoria real. As lacunas R3-1 e R3-2 estão fechadas. Restam três ajustes Minor de texto (R4-1 a R4-3), sem erro de cálculo.

> **Nota de 2026-12-23**: as datas de corte deste arquivo seguem o primeiro calendário, com teste em 2026-05-31. O calendário atual está em AD-004 (`.specs/STATE.md`). O registro do teste tinha então uma entrada; hoje tem duas, e a segunda é a da avaliação atual. O texto abaixo é o da época.

**Date**: 2026-12-23
**Spec**: `.specs/features/03-modelos-avaliacao/spec.md`
**Diff range**: rodada 1 `76a7558..9380239`; rodada 2 `9380239..5b183af`; rodada 3 `5b183af..15bf379`; rodada 4 `fc9e598..3db108d` (branch `feat/03-modelos-avaliacao`)
**Verifier**: sub-agente independente (autor ≠ verificador)
**Método**: mutações em cópias descartáveis, sondas e oráculo com dados inventados. O banco só foi usado pelo pytest, em schema temporário. Nenhum comando `python -m projeto_a` foi rodado contra o banco real e nenhuma tabela real foi lida. Na rodada 4, os resultados reais foram conferidos só pelos arquivos versionados.

Nas tabelas de critérios, as evidências marcadas com "R2" usam as linhas de `5b183af`. As outras usam as de `9380239`. As abreviações dos arquivos de teste estão no início da rodada 1.

---

## Rodada 4 (T12)

Faixa `fc9e598..3db108d`. **Gate**: 685 passed, 1 skipped, 0 failed, em três partes paralelas (345, 142 e 198); ruff limpo; CI verde em `3db108d`. O skip é o mesmo das rodadas anteriores. Depois do gate, `reports/`, `models/` e o `git status` estavam iguais.

### Ordem e registro

| Verificação | Resultado | Evidência |
| ----------- | --------- | --------- |
| Escolha registrada antes do teste | ✅ | `456c001` grava em `STATE.md` e `validacao.csv` o escolhido, o concorrente, a recalibração e a impressão. O commit é de 23:16:59 UTC. O CI recebeu o push às 23:17:03, hora do servidor do GitHub. A entrada do registro é de 23:22:36 e cita esse commit |
| Uma entrada completa | ✅ | `teste_registro.json` tem uma entrada, com métricas e sha256 |
| Impressão | ✅ | Recalculada a partir do contexto do registro. É igual à do registro, à de `STATE.md:211` e à de `validacao.csv` |
| `sha256_metricas` | ✅ | Igual ao de `metricas_teste.csv`. As métricas e a referência da validação no registro também são iguais às dos CSVs |
| Código sem mudança | ✅ | Nada mudou em `src/`, `sql/`, `tests/`, `uv.lock` e `.python-version` desde `fc9e598`. As versões de carga, base e modelagem recalculadas são as do registro |
| Texto do notebook | ✅ | As 22 células de `456c001` não mudaram. Duas, a 14 e a 22, foram acrescentadas depois do teste e só descrevem o resultado |

### Escolha do modelo (MOD-03)

O melhor PR-AUC da validação é 0,867452 (`hgb_15_0.05`), e o limite é 0,862452. A `recencia` (0,817850) fica fora, e a `logistica` (0,863474) é a mais simples acima dele. A mesma regra a aponta como concorrente. Entre os boostings, `hgb_15_0.05` é a referência.

### Critérios de sucesso

| Critério | Resultado | Evidência |
| -------- | --------- | --------- |
| Nove diferenças e a principal com IC | ✅ | `diferencas_teste.csv`: 9 linhas, recalculadas de `metricas_teste.csv`. Principal de PR-AUC: 0,054048 [0,052433; 0,055654] |
| Captura e lift dos três modelos | ✅ | `captura.csv`: contatados, captura, precisão, lift e teto recalculados nas 12 linhas. `logistica`: 14,36% com 10% e 28,10% com 20% |
| Recalibração só pela validação; desvios publicados e discutidos | ✅ | `recalibrado` já está em `456c001`. `calibracao.csv`: decis 2 a 6 da `logistica` acima de 0,05, discutidos no notebook (13 e 14) e em `STATE.md:219` |
| Cinco cortes sem repetição; população completa | ✅ | `estabilidade.csv`: 9 linhas, 5 cortes, sem repetir `(corte, modelo)`. A linha do teste de `populacao_cortes.csv` está `avaliado`, e a taxa confere com as contagens |
| Grupos relevantes sinalizados | ✅ | `auditoria.csv`: 11 de 13 grupos publicados. Onze marcas foram recalculadas e conferem. As de Centro-Oeste e Sul são coerentes, mas ficam no limite do arredondamento e não se decidem pelos valores publicados |
| Uma entrada completa no registro | ✅ | Ver "Ordem e registro" |

Os quatro itens de "Done when" da T12 também estão atendidos, com uma ressalva: que cada comando tenha rodado uma só vez é coerente com os arquivos, mas não pode ser provado por eles (ver "Não verificado").

Conferências cruzadas: os decis somam a população e os abandonos do corte; o Brier e o PR-AUC são iguais em todos os arquivos; `importancia.csv` tem as 21 variáveis; e as faixas etárias somam os positivos, os selecionados e a probabilidade média do corte.

### Privacidade nos resultados reais

- Nenhum grupo com menos de 100 investidores tem métrica. A linha suprimida traz só o nome e a marca.
- **Nenhum ataque estreita o grupo escondido.** Foram testados os positivos, os selecionados no top 20% e a soma das probabilidades. As contagens foram tratadas como números inteiros, com o arredondamento do código. Um programa de otimização também cruzou essas contas com o recall, com os positivos do top 20% de `captura.csv` e com `relevante`. O mesmo atacante acha o vazamento num exemplo inventado com 6 casas.
- Nas outras duas dimensões a regra de AD-014 não se aplica.
- O PR-AUC por grupo não foi atacado.

### Notebook

Executado de novo do início ao fim, numa pasta temporária só com os CSVs. As 14 saídas, com tabelas, frases e figuras, são iguais às versionadas. As células estão numeradas em ordem, e o código só lê `reports/*.csv`. O texto não afirma causalidade e avisa que a probabilidade não serve para estimar o número de abandonos.

### Lacunas da rodada 4, Minor, só de texto

| # | Lacuna | Correção mínima |
| - | ------ | --------------- |
| R4-1 | **O notebook diz que a região não entra no modelo** (célula 19), mas a `uf` é uma das 21 variáveis (`variaveis.py:55`) e a região sai só dela (`140_auditoria.sql`). Quem lê conclui que o modelo não conhece a região. O peso da `uf` é quase nulo em `importancia.csv` | "Gênero e idade não entram no modelo. A região também não, mas a UF, que a define, entra." |
| R4-2 | **A seção 5 do notebook pergunta se o resultado se mantém e não responde.** O gráfico só mostra PR-AUC. O ROC-AUC caiu da validação para o teste, de 0,8213 para 0,8101 na `logistica` e de 0,7673 para 0,7437 na `recencia`. A frase "o PR-AUC sobe com a taxa de abandono" também não vale para a `recencia` entre esses dois cortes | Dizer que a vantagem sobre a recência aparece em todos os cortes comparados, citar a queda do ROC-AUC e trocar "sobe" por "tende a subir" |
| R4-3 | **`STATE.md:210` dá 0,8179 para a `recencia` e o notebook, 0,8178.** O CSV tem 0,817850, um empate de arredondamento | Usar 0,8178 nos dois |

**Depois da rodada**: o autor corrigiu as três no notebook e no `STATE.md` e executou o notebook de novo. O Verifier não reviu essas correções, que são só de texto.

Os demais números da feature 03 no Handoff conferem com os CSVs. Tempos, memória e os dois ensaios vêm dos logs do autor.

Observação: o decil 3 da `recencia` também passa de 0,05 (0,083). Está publicado, mas o notebook só discute o modelo escolhido.

### Lacunas da rodada 3

R3-1 e R3-2 estão fechadas por `61dd08c`, anterior à faixa desta rodada. Os mutantes p5 e p8, refeitos numa cópia, morrem no teste novo (`AUD:307` e `AUD:301`).

---

## Rodada 3 (`15bf379`)

**ACs**: 24 de 24; HIP-03 aprovado. **Gate**: 684 passed, 1 skipped, 0 failed, na primeira execução; ruff limpo; CI verde em `15bf379`. O skip é o mesmo das rodadas anteriores. **Sensor**: os 7 sobreviventes da rodada 2 morrem; 8 mutantes novos, 6 mortos (p1 a p4, p6, p7) e 2 vivos (p5, p8).

### Ataque pela probabilidade média

Atacante próprio, que só usa o que sai em `auditoria.csv` e a linha `todos` de `calibracao.csv`, com 6 casas. Dados inventados, resto de 1 a 99, e quatro cenários: probabilidades comuns, perto de 0, perto de 1 e um grupo com n e sem taxa.

| Investidores | Dimensões | Publicadas | Estreitadas, regra nova | Estreitadas, regra antiga (pior largura) |
| ------------ | --------- | ---------- | ----------------------- | ---------------------------------------- |
| 250 mil | 4200 | 4200 | 0 | 158 (40%) |
| 80 mil | 4200 | 4173 | 0 | 153 (34%) |
| 30 mil | 4200 | 3729 | 0 | 539 (14%) |

- **Sozinho, o ataque não estreita nenhuma dimensão publicada.** O mesmo atacante acha o vazamento na regra antiga, então o resultado não vem de um atacante fraco.
- **A escolha de 3 ou 2 casas não traz o vazamento de volta** nesse ataque: a conta é refeita com a precisão publicada. O leitor do código ainda sabe que 3 casas falharam, e o efeito disso não foi medido.
- **`diferenca` não acrescenta nada**: é sempre a subtração das duas colunas publicadas.
- **Custo**: com 250 mil investidores e probabilidades comuns, as dimensões com 2 casas passam de 22% para 31% com resto de 80 a 99, e de 4,9% para 5,4% com resto de 20 a 79; de 1 a 19, nenhuma. Com 30 mil e probabilidades perto de 0 ou 1, quase metade das dimensões com resto de 80 a 99 sai vazia.

### Lacunas novas, Minor, só de teste

Dois testes do Verifier, fora do repositório, passam no código atual e matam os dois mutantes.

| # | Lacuna | Cenário | Correção mínima |
| - | ------ | ------- | --------------- |
| R3-1 | **Máximo da soma com um grupo que tem n e não tem taxa** (`avaliacao.py:215`). p5 soma o n desse grupo também ao máximo e passa. Os casos novos de `AUD:255` não têm esse grupo | O máximo fica largo demais, e a dimensão sai com 3 casas quando devia ter 2 | Em `AUD:255`, caso de 0,59951 com um grupo de 200 investidores, 10 positivos e probabilidade 0: duas casas |
| R3-2 | **Pessoas sem valor na dimensão no total** (`avaliacao.py:304`). p8 deixa a probabilidade delas fora do total e passa: nos casos novos o resto é sempre um grupo com nome | O resto vem de valores ausentes, a conta usa um total menor que o publicado, e a dimensão sai com 3 casas | Repetir o caso de 0,60049 com `None` no lugar de "pequeno" |

### Documentos

- **AD-014, spec e design** descrevem o código. As frases sobre `estabilidade.csv`, o registro no git e o `TargetEncoder` estão certas, e a linha de HIP-03 também. O `.gitignore` está em ordem.
- **5,4% para 7,1%**: plausível, mas não reproduzido. A proporção depende do tamanho do resto e das fatias dos grupos, que AD-014 não informa. Com resto alto, a minha simulação dá mais.
- **`test_dimensao_sem_resto_pequeno_nao_muda`** trocou 25.000 por 25.001 positivos. Não enfraquece: com 25.000, a conta nova deixa a dimensão vazia, com razão.
- **Falta atualizar**: a rastreabilidade da spec 03, ainda em `In Tasks`.

**Não verificado na rodada 3**: o cruzamento da probabilidade com `relevante`, que usa os valores exatos, com o recall, com o PR-AUC ou com `captura.csv`; dados, tempo e memória reais.

---

## Rodada 2 (`5b183af`)

> Registro da rodada 2.

**Veredito da rodada 2**: ✅ PASS com lacunas Minor. As quatro lacunas Major da rodada 1 estão fechadas, e os 18 mutantes que sobreviviam morrem, cada um no teste escrito para ele. Restam uma parte de critério sem prova (Auditoria AC2, só com recência escolhida e sem calibrador), quatro lacunas Minor de teste e três frases de documento. Nenhuma delas é erro de cálculo. A lacuna 10 espera decisão do usuário e não conta como falha. A T12 continua pendente.

**ACs**: 23 de 24 provados por inteiro, 1 em parte (Auditoria AC2); HIP-03 aprovado. **Edge cases**: 5 de 5. **Gate**: 673 passed, 1 skipped, 0 failed, ruff limpo; CI verde em `5b183af`. **Sensor**: 18 de 18 sobreviventes da rodada 1 mortos; 14 mutantes novos, 7 mortos e 7 vivos. **Asserções**: nenhuma foi enfraquecida.

| Lacuna | Situação | Evidência |
| ------ | -------- | --------- |
| 1 | ✅ Fechada | `UTR:275`, `:293-294`; dt12, dt12b e vt02 mortos |
| 2 | ✅ Fechada | `AVL:175-179`; dt07 morto, e também n11, que lê a taxa do teste por outra consulta |
| 3 | ✅ Fechada | `REG:269`, `:291-293`; dr40 morto |
| 4 | ✅ Fechada | `AVL:185-192`; dr06 e dr07 mortos |
| 5 | ⚠️ Parcial | `AVL:657-684` prova o PR-AUC (dr08 morto). O top 20% não: ver R2-1 |
| 6 | ✅ Fechada | `AUD:285-300`; va19 morto |
| 7 | ✅ Fechada | `MOD:160-161`; vm07 e vm08 mortos |
| 8 | ✅ Fechada | `MOD:276`, `REG:304`, `BOO:74`; vm02, dr04 e va09 mortos |
| 9 | ✅ Fechada | `AVL:475-479`, `:773`, `TRE:116-122`; dr15, dr26, dr25 e dt06 mortos. Ver R2-2 e R2-5 |
| 10 | ⏳ Aberta por decisão | O limite está descrito em AD-014 |
| 11 | ✅ Fechada | AD-014 |
| 12 | ✅ Fechada, frase incompleta | `spec.md:168`. Ver R2-7 |
| 13 | ✅ Fechada | `avaliacao.py:91`, `:274-282`. Ver "Arredondamento" |
| 14 | ⚠️ Parcial | `spec.md:37` e `design.md:55` corrigidos; `design.md:71` não. Ver R2-6 |
| 15 | ✅ Fechada, frase imprecisa | Aceita por escrito em `spec.md:169`. Ver R2-8 |
| 16 | ✅ Fechada | `git check-ignore` confirma que a regra cobre a pasta |

### Lacunas novas ou restantes, todas Minor

Os sete mutantes vivos não são equivalentes: seis testes do Verifier, fora do repositório, passam no código atual e matam os sete.

| # | Lacuna | Cenário | Correção mínima |
| - | ------ | ------- | --------------- |
| R2-1 | **Top 20% da auditoria com a recência** (`avaliacao_teste.py:352`, AUD-02 AC2). n02 seleciona pela probabilidade, e não pelos dias, e passa. No cenário sintético as duas ordens dão o mesmo recall e a mesma seleção por gênero | A recência vence sem calibrador, e `recall_top20` sai diferente da captura de `captura.csv` | Chamar `auditar` com ranking sorteado e probabilidade constante, e conferir recall e seleção por gênero |
| R2-2 | **Sorteio da importância** (`:365`). n01 usa as 50.000 últimas linhas e passa: `AVL:773` só exige a última, e com 50.001 linhas isso não distingue sorteio de `tail` | As linhas vêm em ordem de código, e a importância sai de uma ponta do corte | Usar 100.000 linhas e exigir índices das duas metades |
| R2-3 | **Fronteiras do arredondamento** (`avaliacao.py:91`, `:274-282`). n04 e n05 trocam 12 casas por 4. n03 deixa sem arredondar só a parte do recall em `relevante` | Um desvio de 0,05004 deixaria de contar | Casos de 0,05001 nas duas funções, e recall de 0,28 e 0,18 contra 0,23 no corte |
| R2-4 | **`stderr` no sucesso** (`:462`). n10 imprime a taxa ali. O teste novo olha só os logs, e `AVL:245`, só a saída padrão | Improvável: nada no módulo imprime | `capsys.readouterr().err == ""` em `AVL:185` |
| R2-5 | **Marca `suprimido` da linha `todos`** (`:324`). n13 esvazia as taxas sem marcar. Só com menos de 100 investidores | Não ocorre no tamanho real | `tabela["suprimido"].all()` em `AVL:475` |
| R2-6 | **`design.md:71` ainda diz `TargetEncoder()`**, contra a linha 55, a spec e o código | Quem seguir essa linha perde a repetição idêntica de MOD-06 | Trocar por `TargetEncoder(cv=StratifiedKFold(...))` |
| R2-7 | **`spec.md:168` não cita `estabilidade.csv`**, que com menos de 100 publica a taxa base, o número que `populacao_cortes.csv` esconde (por leitura) | Não ocorre no tamanho real | Acrescentar o arquivo à frase |
| R2-8 | **`spec.md:169`: apagar o registro só aparece no histórico depois do commit.** O arquivo não é ignorado pelo git, mas nada obriga a versioná-lo logo | O registro é apagado entre a avaliação e o commit, e a segunda execução sai como `primeira` sem rastro | "depois do commit da T12", e versionar o registro logo após a execução |

### Arredondamento a 12 casas

- **Não muda resultado que não devia.** Contra a conta exata com frações, em 739.600 pares pequenos, a versão antiga errava 670 e a nova, nenhum. Em 60.000 pares com denominadores de 1.000 a 250.000, escolhidos rente ao limite, nenhum erro. A menor distância possível de 0,05 nesse tamanho, 8 × 10⁻¹³, ainda sobrevive ao arredondamento.
- Faixa vazia (`NaN`) continua contando como falso.
- A impressão muda, porque `avaliacao.py` entra em `versao_modelagem`. Sem efeito agora: a avaliação real não rodou.

### Documentos

- **AD-014**: verdadeiro. Os 4,8% e os 43% são os da rodada 1, com 250 mil investidores. O texto diz que é a previsão do modelo e que não há regra para o caso. A frase da calibração está certa: um único decil suprimido só ocorre com 999.
- **Spec e design**: verdadeiros para o código, com as ressalvas R2-6 a R2-8. A spec diz abertamente que o mínimo de 1.000 não é conferido.
- **`.gitignore`**: a regra funciona. O comentário novo ficou no meio do bloco de dados, então `*.zip`, `*.gz` e `*.parquet` parecem fazer parte dele. Só estética.
- **Lições L-016 a L-020**: fiéis às lacunas da rodada 1.
- **Falta atualizar**: a linha de HIP-03 na spec 02, que ainda "espera o Verifier da feature 03", e a rastreabilidade da spec 03, ainda em `In Tasks`.

### Gate e sensor

- **Cada teste roda uma vez**: a coleta completa tem 674 testes. As seis partes do `full.sh` somam 674, sem repetição e sem diferença.
- **Duas execuções do gate.** Na primeira, 2 testes falharam com `ArrayMemoryError` ao pedir menos de 300 KB: `UTR` (duas execuções) e `TRE` (base reconstruída). A segunda passou inteira. Durante ela, a memória que o Windows ainda podia reservar caiu de 13,9 para 3,7 GB. A causa é o ambiente, não o código, mas a T12 deve rodar com folga de memória.
- **Mortes falsas descartadas.** Na primeira passada, n01, n02 e n04 caíram em dois testes de `test_base_modelo.py`, que não usam as linhas mudadas. Rodados de novo, sobreviveram. O arquivo passou inteiro em 12 execuções seguintes, seis por vez. A causa não foi identificada; pode ter sido a mesma falta de memória.
- **Mutantes**: todos rodaram com os 14 arquivos de teste que citam treino, modelos ou avaliação.

| Mutante novo | Mudança | Resultado |
| ------------ | ------- | --------- |
| n01 | Importância com as últimas 50.000 linhas | ❌ Vivo |
| n02 | Top 20% da auditoria pela probabilidade | ❌ Vivo |
| n03 | `relevante`: recall sem arredondar | ❌ Vivo |
| n04, n05 | 4 casas em `relevante` e em `needs_recalibration` | ❌ Vivos |
| n06, n07 | `relevante` sem o recall; sem valor absoluto | ✅ Mortos |
| n08, n09 | `>=` no lugar de `>` nas duas funções | ✅ Mortos |
| n10 | Taxa do teste em `stderr` | ❌ Vivo |
| n11 | `treinar` lê a taxa do teste por outra consulta | ✅ Morto |
| n12 | Concorrente exclui o escolhido, e não a recência | ✅ Morto |
| n13 | Linha `todos` pequena sem a marca | ❌ Vivo |
| n14 | Amostra sem positivo com PR-AUC | ✅ Morto |

**Não verificado na rodada 2**: os arquivos fora do diff não foram relidos, e o tempo e a memória no tamanho real continuam estimados.

---

## Rodada 1 (`9380239`)

> Registro da rodada 1. As situações das tabelas de critérios e de rastreabilidade foram atualizadas nas rodadas 2 e 3; o resto é o texto da época.

**Veredito da rodada 1**: ❌ FAIL, por testes que não provam o que a spec pede. **Nenhum erro de comportamento que descumpra um critério no tamanho real foi encontrado**; há desvios Minor de fronteira ou de documento (lacunas 10 a 16). O código atual passa nos 13 testes do Verifier que matam os mutantes sobreviventes. Mas 18 defeitos plantados passam pela suíte, e os das lacunas 1 a 4 mudariam a escolha do modelo, o uso do teste, o IC principal ou o sigilo da taxa do teste. A T12 não foi feita e está listada como pendente.

**Fechar antes da T12**: tudo o que mexe em `src/` ou `sql/` muda a impressão (AD-010). Depois da avaliação real, a mesma correção exigiria `--nova-avaliacao`. Correções só em `tests/` não têm esse custo.

**Alcance**: a revisão e as mutações cobriram os 26 arquivos de `76a7558..9380239`, que são a feature 03 e a mudança do AD-014. O resto de `main...HEAD` é das features 01 e 02, já validadas.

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
| T12 | ✅ Done | Conferida na rodada 4 |

---

## Spec-Anchored Acceptance Criteria

✅ aprovado · ⚠️ o teste não prova uma parte do critério, embora o código a cumpra. Situação da rodada 3; as lacunas da rodada 1 ficam citadas.

### Treinar

| AC | Resultado definido na spec | Evidência | Situação |
| -- | -------------------------- | --------- | -------- |
| 1 (MOD-01) | Só treino e validação lidos; ajuste só no treino; códigos só no agrupamento; quatro pares; −2, −1, 0 sem não finitos | `UTR:125-158` — só linhas de treino chegam a `fit`, com `len(X) == len(so_treino)`; `UTR:161-203`; `UTR:248-254` — `LeakageError` antes do ajuste; `MOD:78`, `:180`, `:186`; `MOD:243-255` — `get_params`; `TRE:177-236` — cadeia de versões. R2: `AVL:175-179` — a única leitura tem `{"papeis": ["treino", "validacao"]}`; `MOD:160-161` — a logística usa as 21 variáveis | ✅ Lacunas 2 e 7 fechadas |
| 2 (MOD-02) | Seis linhas; um escolhido e um concorrente; recência nunca concorrente; métricas antes da recalibração | `UTR:62-72` — `tabela["modelo"].tolist() == list(CANDIDATOS)` e `concorrente != "recencia"`; `UTR:75-93` — `METRICAS == approx(esperado)`, recalculadas sem calibrador; `TRE:70-93` | ✅ |
| 3 (MOD-03) | Ganho menor que 0,005 → o mais simples | `MOD:266-283` — `selecionar(pr_auc) == esperado`, 8 casos. R2: `UTR:275`, `:293-294` — em `treinar`, as três escolhas dentro da tolerância | ✅ Lacuna 1 fechada |
| 4 (MOD-04) | Desvio > 0,05 → sigmoide só na validação e `recalibrado = true`; o teste nunca ajusta | `CAP:84-99` — `needs_recalibration(tabela) is esperado`; `UTR:207-245` — `chamadas[0]["X"].index.equals(validacao.index)` e `method == "sigmoid"`; `AVL:492-522` — qualquer `fit` no teste levanta erro | ✅ |
| 5 (MOD-05) | Modelos, manifesto, contexto completo, impressão na linha escolhida, proveniência do banco | `TRE:70-126` — `contexto["pipeline"] == {...}` com as três versões; `TRE:129-148` — modelos salvos repetem `validacao.csv`; `TRE:239-314`; `MOD:361` — a impressão muda com cada campo; `MOD:393-413`; `VER:76-103` | ✅ Lacuna 9 fechada em `TRE:116-122` |
| 6 (MOD-06) | Duas execuções → `validacao.csv` idêntico | `TRE:151-173` — `depois[nome] == antes[nome]`, em bytes; `UTR:257-267` — `assert_frame_equal(..., check_exact=True)` | ✅ |

### Avaliação única no teste

| AC | Resultado definido na spec | Evidência | Situação |
| -- | -------------------------- | --------- | -------- |
| 1 (AVA-01) | Entrada durável antes da leitura; completa só no sucesso; retomada só com o mesmo contexto | `AVL:178-230` — `json.loads(leituras[0].registro)` com `(None, None)` nos campos do teste; `REG:108-133`, `:137-151` — `fsync` e troca atômica; `AVL:886-956`, `:959-1040` | ✅ |
| 2 (AVA-01) | Contexto diferente → código 1 sem ler; `atol=1e-4`, `rtol=0`; `--nova-avaliacao` acrescenta; versões antigas pedem a etapa | `AVL:742-774` — 0,0001 passa e 0,0002 falha, na validação e no teste; `AVL:777-856`, `:1100-1215`; `REG:61-77`, `:84-105`, `:167-241`, `:293` | ✅ Lacuna 8 fechada em `REG:304` (R2) |
| 3 (AVA-02) | Três modelos × três métricas com IC de 95% pareado | `AVL:234-260`; `BOO:73-96`. R2: `REG:291` — `assert_frame_equal(metricas, resumir(boot, pontual))`, com empates só na probabilidade | ✅ Lacuna 3 fechada |
| 4 (AVA-03) | Três pares fixos por métrica, IC, `ic_exclui_zero`, `principal` só em concorrente − recência | `AVL:262-278`; `REG:253-290`; `BOO:13-50`. R2: `REG:293` — `assert_frame_equal(pares, diferencas(...))` | ✅ Lacuna 3 fechada |
| 5 (AVA-04) | Repetir → CSVs idênticos | `AVL:727-737` — `foto(saida_avaliada) == antes`, em bytes, e o registro sem regravar; `BOO:99-107` | ✅ |
| 6 (AVA-01) | População completada só no sucesso; nenhuma taxa antes; falha preserva | `AVL:526-564` — `estado_alvo` de `pendente` a `avaliado`, `outras == antes[:-1]`; `AVL:931-939` — arquivos intactos na falha. R2: `AVL:185-192` — o único número nos logs é o de investidores | ✅ Lacuna 4 fechada (`stderr` em R2-4) |

### Captura e calibração

| AC | Resultado definido na spec | Evidência | Situação |
| -- | -------------------------- | --------- | -------- |
| 1 (AVA-05) | n 2; 0,6667; 1,0; 3,3333 | `CAP:10-29` — os sete valores com `abs=5e-5` | ✅ |
| 2 (AVA-05) | Empate pelo bucket crescente | `CAP:32-41` — `positivos_capturados == [1]` nas duas ordens de entrada; `AVL:375-391` — todos empatados, na ordem do bucket | ✅ |
| 3 (AVA-06) | 3 modelos × 4 k, com teto | `AVL:338-372` — captura, precisão, lift e teto recalculados com 6 casas | ✅ |
| 4 (AVA-07) | 10 faixas ±1; Brier geral; decil < 100 suprimido | `CAP:65-80` — `tabela["n"].tolist() == tamanhos`; `AVL:394-420` — taxas e Brier recalculados; `AVL:434-455` — decil de 99 vazio, os de 100 publicados e o cálculo interno inteiro | ✅ Lacuna 9 fechada em `AVL:475-479` (marca em R2-5) |
| 5 (AVA-08) | Verdadeiro só com desvio > 0,05 | `CAP:84-99` — 0,05 é falso e 0,0501 é verdadeiro. R2: `CAP:99` — 0,55 − 0,50 é falso | ✅ (fronteira em R2-3) |

### Estabilidade, importância e auditoria

| AC | Resultado definido na spec | Evidência | Situação |
| -- | -------------------------- | --------- | -------- |
| Estabilidade 1 (EST-01) | Todos os cortes até a validação, só com treinos anteriores | `UTR:294-336` — chaves `== esperado`, Brier vazio só na primeira, `args["X"].index.equals(anteriores.index)`; `UTR:357-366` — só o corte invertido cai | ✅ |
| Estabilidade 2 (EST-02) | Linhas do teste por `(corte, modelo)`, sem repetir | `AVL:458-489` — `linha[metrica] == metricas[modelo, metrica]` e `len(chaves) == len(set(chaves))`; `AVL:727-737` | ✅ |
| Importância 1 (AUD-01) | 21 variáveis em ordem decrescente | `AVL:661-673` — `len(linhas) == 21` e `quedas == sorted(quedas, reverse=True)`; `AVL:676-696` — `importances.shape == (21, 5)` | ✅ (sorteio em R2-2) |
| Auditoria 2 (AUD-02) | Colunas por gênero, idade e região, com o top 20% global | `AVL:570-617` — cada taxa `== approx(taxas, abs=1e-6)`, recalculada por grupo; `AUD:55-115`. R2: `AVL:657-684` — PR-AUC por gênero com os dias R3: `AVL:689-706` — recall e seleção seguem o ranking, com probabilidade constante | ✅ Lacuna 5 fechada |
| Auditoria 3 (AUD-02) | n < 100 → só o nome; < 20 positivos → só contagens | `AUD:28-35` — linha do grupo de 99 toda vazia; `AUD:38-52` — 15 e 19 positivos sem métricas, 20 com; `AVL:619-630` | ✅ |
| Auditoria 4 (AUD-03) | Junção só depois da pontuação; nada disso no modelo | `AVL:633-658` — `colunas == list(FEATURES)` em toda chamada, com pelo menos três antes da consulta; `AVL:1218-1229` | ✅ |
| Auditoria 5 (AUD-02, AD-014) | Resto de 1 a 99: sem positivos, 3 casas, depois 2, depois vazio; `diferenca` dos arredondados; `relevante` do exato | `AUD:188-282` — o ataque por subtração refeito não estreita positivos nem selecionados; `AUD:271` — limites de 1 e 99; `AUD:301-314` — `taxa_base == round(..., 2)` e a dimensão sem resto não muda. R2: `AUD:300` — `diferenca == [0.05, 0.05, 0.051]` R3: `AUD:255-286` — a soma das probabilidades do resto não tem limite | ✅ Lacunas 6 e 10 fechadas (R3-1 e R3-2) |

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

O Verifier não alterou `spec.md`.

| Requirement | Rodada 1 | Rodadas 2 e 3 |
| ----------- | -------- | ------------- |
| MOD-01, MOD-03 | ❌ Needs Fix (teste) | ✅ Verified |
| MOD-02, MOD-04, MOD-05, MOD-06 | ✅ Verified | ✅ Verified |
| AVA-01, AVA-02, AVA-03 | ❌ Needs Fix (teste) | ✅ Verified |
| AVA-04 a AVA-08 | ✅ Verified | ✅ Verified |
| EST-01, EST-02 | ✅ Verified | ✅ Verified |
| AUD-01, AUD-03 | ✅ Verified | ✅ Verified |
| AUD-02 | ❌ Needs Fix (teste) | ✅ Verified na rodada 3 |
| HIP-03 (feature 02) | ✅ Verified | ✅ Verified |

---

## Pendente da T12

Nada pendente. Os seis critérios de sucesso, o registro no Handoff antes do teste e o notebook foram conferidos na rodada 4. Tempos e memória estão no Handoff, sem conferência independente.

## Suspeitas e observações, sem ação pedida

- Publicar 2 casas numa dimensão revela que 3 casas falharam na conferência. Não foi medido se isso ajuda a deduzir o resto.
- Em `importancia.csv`, `part_outros_12m` e `valor_a_vencer_6m` têm queda e desvio iguais a zero. Respondido depois da rodada pela sessão gerente, que consultou o banco sem ler o alvo nem linhas de teste de `base_modelo`: as duas valem 0 nas 837.427 linhas de treino e validação. Nenhuma compra desses cortes cai na janela de `valor_a_vencer_6m` (o menor intervalo entre compra e vencimento é de 696 dias), e não há título desconhecido para `part_outros_12m` (QUA-04). Não é erro em `122_vencimentos.sql`. O corte de teste não foi consultado.
- Com a amostra de 10% há só 1.000 buckets, então restam empates depois do escore e do bucket. Eles seguem a ordem de código de `ler_base`: o resultado é determinístico, mas a spec não cita esse terceiro critério.

## Não verificado

- Tabelas reais: a rodada 4 conferiu a coerência entre os arquivos versionados, não o cálculo deles a partir do banco. Os intervalos do bootstrap, os PR-AUC, os ROC-AUC e a importância não podem ser refeitos só com os CSVs.
- Tempos, memória e os dois ensaios da T12: vêm dos logs do autor.
- Que `treinar` e `avaliar-teste` rodaram uma única vez. Os arquivos são coerentes com isso, mas uma execução anterior com o registro apagado não deixaria rastro.
- `models/`: fora do git, não foi aberto.
- O desvio que levou a recalibrar: a tabela de decis da validação não é publicada. Está provado que a decisão foi registrada antes do teste, não o número que a causou.
- Queda de energia ou morte forçada do processo entre a gravação do registro e a publicação. A ordem e o `fsync` foram conferidos por teste.
- O que o PR-AUC por grupo revela sobre o resto; AD-014 também declara que não analisou.
- CI: não foi consultado na rodada 1. Verde em `5b183af` na rodada 2.
