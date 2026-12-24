# 04 — README e publicação — Validation (segunda avaliação)

**Veredito (T1 a T6)**: ✅ PASS com ressalvas. Os 17 requisitos em escopo têm evidência, todos os números do README conferem com os CSVs e o gate passa. Há seis lacunas, nenhuma acima de Minor. Uma é um erro de texto que precisa ser corrigido antes da T7: o README diz que a região não entra no modelo, mas a UF, que define a região, entra (L1). Outra é que os testes do README deixam passar muitas trocas no texto corrido (L2). A T7 (PUB-02) está pendente de propósito, à espera do "sim" do usuário.

**Date**: 2026-12-23
**Spec**: `.specs/features/04-readme-publicacao/spec.md`
**Diff range**: `5a46225..d4d2f3a` (branch `feat/04-readme-publicacao`), mais a conferência dos requisitos no estado atual
**Verifier**: sub-agente independente (autor ≠ verificador)
**Método**: clone descartável do commit `d4d2f3a`, oráculo próprio para os números, reexecução das figuras e dos notebooks numa pasta à parte e mutações em outras duas cópias. Nenhum comando do pipeline foi rodado sobre os dados, o banco ou as pastas reais. Os testes usaram bancos próprios (`verif_f04b*`) no `projeto-a-db`, já apagados. O banco `projeto_a` não foi acessado.

Abreviações: `all` = `tests/unit/test_all.py`, `pub` = `tests/unit/test_publicacao.py`, `fig` = `tests/unit/test_figuras.py`, `readme` = `tests/unit/test_readme.py`, `e2e` = `tests/e2e/test_pipeline.py`, `qua` = `tests/integration/test_qualidade.py`.

---

## Primeira avaliação

A feature já tinha sido verificada com o corte de teste em 31/05/2026. Aquele relatório está no commit `5a46225`. Este o substitui, porque o corte passou para 31/12/2025 e os relatórios, as figuras, os notebooks e o README foram refeitos.

---

## Task Completion

| Task | Status | Notas |
| ---- | ------ | ----- |
| T1 | ✅ | `figuras.py` não mudou desde `5a46225`. Figuras refeitas são iguais às versionadas, byte a byte |
| T2 | ✅ | `__main__.py` e `publicacao.py` não mudaram desde `5a46225`. As 6 mutações unitárias morrem |
| T3 | ✅ | 8 testes ponta a ponta passam e 3 mutações morrem. CI verde em `d4d2f3a` |
| T4 | ✅ | Relatórios, figuras, tempos e manifesto coerentes entre si e com o registro |
| T5 | ✅ | Números certos. Ressalvas L1, L2, L3 e L6 |
| T6 | ✅ | Reprodução feita pelo autor. Ver "PUB-01" |
| T7 | ⏳ Pendente | O repositório está privado (`gh repo view`), e `c213082`, citado no README, ainda não está no `main` |

---

## Spec-Anchored Acceptance Criteria

| Requisito e resultado pedido | Evidência | Resultado |
| ---------------------------- | --------- | --------- |
| **FIG-01** 5 PNGs só dos CSVs e de `CORTES`, sem banco | `fig:109-112` — `main(["figuras"]) == 0`, nomes `== NOMES`, com a conexão proibida | ✅ |
| **FIG-02** CSV ausente: código 1, arquivo e comando | `fig:131-136` — `== 1`, `nome in erro`, comando no erro, nenhuma figura gravada | ✅ |
| **FIG-03** captura por k, três modelos e acaso | `fig:166-177` | ✅ |
| **FIG-03** calibração com diagonal, sem suprimidos | `fig:190-192` | ✅ |
| **FIG-03** cortes: histórico, alvo e papel no calendário novo | `fig:145-153` | ✅ |
| **FIG-03** estabilidade; pendente não vira zero | `fig:199-207` | ✅ |
| **FIG-03** KM com IC, quatro horizontes, só elegíveis; aviso se não houver nenhum | `fig:215-237`, `fig:248-250` | ✅ |
| **FIG-03** títulos e eixos em português | `fig:265-287` | ✅ |
| **EXE-01** (AC1) ordem das 7 etapas, em pastas próprias | `all:169-177` | ✅ |
| **EXE-01** (AC1) para no primeiro erro e preserva o conjunto | `all:231-242`; `pub:127-128`, `pub:147-148` | ✅ |
| **EXE-01** (AC1) registro separado, incompleto e retomável | `all:238`, `all:272-277`; `pub:193-195` | ✅ |
| **EXE-01** (AC4) `--nova-avaliacao` só se informada; contexto recusado não altera nada | `all:172`, `all:260-262`; `e2e:277-279` | ✅ |
| **EXE-02** uma linha por etapa, `pct` e `total_sem_download` | `all:196-204`; `e2e:207-213` | ✅ |
| **EXE-02** manifesto da carga efetiva; registro concluído só ao publicar | `all:211`; `e2e:203`; `pub:105-113` | ✅ |
| **EXE-03** pula `baixar`, com zero segundos | `all:216-219` | ✅ |
| **EXE-03** ZIP ou manifesto ausente, ou hash divergente: código 1 antes de tocar em tabelas e saídas | `e2e:244-249` | ✅ |
| **E2E-01** (AC1) pipeline em subprocesso, código 0, saídas completas | `e2e:186`, `e2e:194-217` | ✅ |
| **E2E-01** (AC4) B recusado, autorizado com falha e retomado uma só vez | `e2e:277-310` | ✅ com L5 |
| **E2E-02** figuras do README existem na saída | `e2e:223` com `e2e:194-201` | ✅ |
| **E2E-03** schema apagado com ou sem erro; `public` e pastas reais intactos | `e2e:189-190`, `e2e:319-323` | ✅ |
| **DOC-01** primeiro parágrafo: escolhido, PR-AUC, IC e captura | `readme:118`; recência vencedora em `readme:128-134`; leitura de `README.md:5` | ✅ |
| **DOC-02** seções na ordem | `readme:161`; ordem dentro de Resultados por leitura (`README.md:47-129`) | ✅ |
| **DOC-03** número cita o CSV de origem | `readme:172-185`, `readme:271`, `readme:333`; recálculo completo abaixo | ✅ com L2 e L6 |
| **DOC-04** limitações da spec | `readme:141-143`, `readme:358-375`; item a item abaixo | ✅ com L1 e L3 |
| **DOC-05** glossário | `readme:380` — os 12 termos | ✅ |
| **DOC-06** como reproduzir | `readme:396-416`; leitura de `README.md:156-189` | ✅ |
| **DOC-07** ODbL 4.3 e 4.6(b); MIT | `readme:419-431` | ✅ |
| **PUB-01** artefatos no clone antes de rodar | No meu clone de `d4d2f3a`, os 29 caminhos citados no README estão no git | ✅ |
| **PUB-01** reprodução com contexto idêntico e registro intacto | Execução do autor; ver abaixo | ✅ pela evidência do autor |
| **PUB-02** repositório público depois do "sim" | — | ⏳ Pendente (T7) |

**Status**: 17 de 18 requisitos atendidos e 1 pendente de propósito. Nenhuma cláusula vaga demais para conferir.

**Casos de borda.** Supressão, recência vencedora, desvio de 0,04 na validação e 0,08 no teste, promoção interrompida e mês vazio na fonte têm teste e passam.

---

## Calendário

- `cortes.py:91` fixa 31/12/2025. As datas, os papéis e o histórico de 12 meses são os de AD-004 (`tests/unit/test_cortes.py:8-28`, `qua:175-183`).
- `sql/032` e `qualidade.py:66-85` param a carga se faltar um mês inteiro entre o início do histórico e 30/06/2026 (`qua:159-169`, com os meses das duas pontas e um do meio).
- Um mês vazio depois do alvo, como julho de 2026, não impede a carga. O teste prova isso só na função interna (L4). Conferi a falta no arquivo da fonte, cujo sha256 é o do manifesto, contando só linhas por mês: 1.730.044 em junho, nenhuma em julho e 1.556.629 em agosto.
- O Kaplan-Meier observa até 30/06/2025, então julho de 2026 também fica fora dele (`hipoteses.py:99-100`).

---

## README

**Números.** Recalculei em decimal, direto do texto dos CSVs, 35 frases e as 29 linhas de dados das tabelas. Não houve divergência. Isso inclui 0,869 e 0,815, da primeira entrada do registro. Os décimos 5 e 6 são os únicos acima de 0,05, o modelo prevê a mais nos dez décimos e nos 13 grupos, e a vantagem aparece nos quatro cortes comparados.

**Honestidade sobre a segunda avaliação.** O primeiro parágrafo diz que é a segunda e que os meses já tinham sido usados (`README.md:5`). As limitações dizem que julho de 2026 falta na fonte, que a troca foi decidida depois de o primeiro resultado ser conhecido (139), que nenhum mês é inédito (140) e que as duas avaliações não se comparam direto (141). Nada apresenta a primeira como a única ou a atual. A busca por frases da versão antiga ("subestima", "11 dos 13", "17 meses", "uma entrada") não achou nada.

**DOC-04, item a item.** Data de extração (144), 12 meses de histórico (145), vencimento sem recompra (146), janela de 6 meses (147), valores positivos (148), só códigos ligados e a taxa dos sem cadastro (149), amostra (150), código de compra (151), não causal (152), entradas do registro (139 a 141), recalibração e desvio no teste (143), supressões (153). Todos presentes.

**Causalidade e exagero.** Nenhuma afirmação causal. O texto diz que o ganho é pequeno e que o IC não cobre outros semestres. Ressalvas: L1 e L3.

---

## Figuras e notebooks

- **Figuras.** Regerei as cinco a partir dos CSVs: são iguais às versionadas, byte a byte. Abri as cinco. Valores, datas, papéis, acaso, diagonal e IC batem com os CSVs. Um rótulo do Kaplan-Meier, 0,5305 como 53,0, sai 53,1 pelo arredondamento comum; é efeito do ponto flutuante, sem consequência.
- **Notebooks.** Os três leem só `reports/*.csv`. Reexecutei cada um numa pasta à parte: as 26 saídas são idênticas às salvas. Não há erro, aviso nem caminho pessoal. O texto bate com os números. Ressalva no `03_resultados` (L3).

---

## Relatórios e registro

- **Registro.** Duas entradas. A primeira é igual à do commit `5a46225`. O `sha256_metricas` da segunda é o do `metricas_teste.csv` versionado, com quebras LF: `2ed3b91a…`. As referências numéricas são as dos CSVs, os dados são os do manifesto e as três versões do código, recalculadas no clone, são as registradas. A impressão recalculada confere.
- **Coerência entre CSVs.** Diferenças, captura, lift, teto, soma dos décimos, Brier, estabilidade, canal, população e auditoria fecham entre si.
- **AD-008 e AD-014.** O resto não publicado tem 64 investidores em gênero e também em região. Refiz o ataque por subtração com abandonos, selecionados e soma das probabilidades: nos seis casos o intervalo possível vai de 0 ou menos até 64 ou mais, então as taxas estão protegidas. O tamanho 64 é dedutível, como AD-014 aceita. Contagens pequenas de pessoas jurídicas e de idade `00` não dependem do alvo, e AD-008 aceita contagens de cobertura desse tipo.
- **Git.** Procurei pelo nome dos arquivos em todo o histórico das referências locais e de `origin/*`: nenhum ZIP, modelo, banco ou `.env`. Os únicos CSVs são os 14 agregados de `reports/`. Referências que só existam no GitHub não foram conferidas.

**Ordem entre a escolha e o teste.** Na segunda avaliação, o git **não prova** que a escolha foi registrada antes da leitura do teste: `validacao.csv` e `metricas_teste.csv` entraram no mesmo commit, `b46c75f`. O README diz isso (`README.md:189`). O que dá para afirmar:
- O calendário foi fixado em `c213082`, às 21:02:44, e a execução começou às 21:05:26 (`tempos.csv`).
- A versão da modelagem, que contém a regra de escolha, é a mesma nas duas entradas. A regra, portanto, não mudou depois do primeiro resultado.
- O código grava a entrada do registro antes de ler o teste (`avaliacao_teste.py:447-451`).
- A segunda entrada está datada de 21:11:05, o início de `avaliar-teste`.

As datas vêm da máquina do autor. Na primeira avaliação, a escolha tem commit próprio, `456c001`.

---

## PUB-01: reprodução (evidência do autor)

Não repeti a T6, que exige os dados reais. O log do autor (`t6b.txt`) mostra as sete etapas em ordem, "avaliação repetida, impressão 3afba6c77d16" e a lista completa de arquivos publicados. Os horários são compatíveis com os 585,6 s declarados. O log não mostra o código de saída nem a comparação dos arquivos, e o clone já foi apagado. Essas duas partes são só declaração do autor, em `.specs/STATE.md`.

---

## Discrimination Sensor

Cada mutação trocou um trecho único numa cópia, num processo novo de `pytest`. Antes, conferi que o código importado era o da cópia. Os controles sem mutação passam: 118 testes do README, das figuras, de `all` e do calendário, 36 do calendário com banco e 8 ponta a ponta.

| Mutações | Onde | Resultado |
| -------- | ---- | --------- |
| Alvo com data errada; papéis trocados; acaso errado; eixos trocados; suprimido desenhado; pendente vira zero; comando errado; IC achatado | `figuras.py` | ✅ 8 mortas |
| `--nova-avaliacao` sempre; total soma `baixar`; treino e teste trocados; não restaurar; promover o registro; não concluir o registro | `__main__.py`, `publicacao.py` | ✅ 6 mortas |
| Corte antigo; corte um mês à frente; tolerar um mês vazio; início do histórico errado; último mês fora; `<` vira `<=`; alvo da validação no lugar do teste | `cortes.py`, `qualidade.py`, `sql/032` | ✅ 7 mortas |
| Fim da checagem de meses 31 dias depois do alvo | `qualidade.py:122` | ❌ Sobreviveu, também com a suíte inteira (L4) |
| Tabela criada em `public`; `--nova-avaliacao` sempre; modelos fora da publicação | ponta a ponta | ✅ 3 mortas |
| Diferença principal; PR-AUC da primeira avaliação; colunas da captura trocadas; número inexistente; número na linha suprimida; meses "inéditos" | `README.md` | ✅ 6 mortas |
| 28 trocas no texto corrido, listadas em L2 | `README.md` | ❌ 28 sobreviveram (L2) |
| Conferências do resumo e da calibração desligadas | `readme:53-76` | ✅ 2 mortas |
| Leitura de milhares desligada; leitura de números desligada; tolerância 100 vezes maior | `readme:28`, `readme:180` | ❌ 3 sobreviveram (L2) |

**Sensor depth**: ampliado, por injeção manual de falhas.
**Result**: 32 de 64 mortas — ❌ os testes do texto do README não discriminam. No código, 24 de 25 mortas. As sobreviventes são as tarefas de correção L2 e L4.

As do README foram escolhidas para atingir pontos cegos suspeitos, então a proporção não mede o texto inteiro. As 27 trocas de texto que não mudam a ordem das seções, aplicadas todas juntas, também passam na suíte sem banco.

---

## Gate Check

| Parte | Resultado |
| ----- | --------- |
| `uv run ruff check .` | Limpo |
| `uv run ruff format --check .` | Limpo, 93 arquivos |
| `uv run pytest -q` (805 testes: 454 sem banco, 343 de integração e 8 ponta a ponta) | **804 passed, 1 skipped, 0 failed**, 182 s |

- **Skip**: `tests/unit/test_avaliacao_auditoria.py:206`, um grupo de uma pessoa não se divide. Justificado.
- **Aviso**: uma conexão do `psycopg` não fechada em `test_avaliar_teste.py`. Sem efeito no resultado.
- **Contagem**: 802 testes em `5a46225` e 805 agora. Entraram três de mês vazio e um de cobertura. Saiu um caso parametrizado de cobertura em `test_cortes_db.py`, com início em 02/06/2023. Ele provava que nem o histórico de 12 meses estava coberto e ficou redundante, porque agora o histórico de vencimentos também tem 12 meses. Li as asserções alteradas em `tests/unit` e `tests/integration`: trocam datas e valores do calendário, e nenhuma ficou mais fraca.
- **Pastas reais**: os 23 arquivos de `reports/` e `models/` têm os mesmos hashes antes e depois.
- **CI**: verde em `d4d2f3a`.

---

## Code Quality

| Princípio | Status |
| --------- | ------ |
| Código mínimo, sem abstração ou opção a mais | ✅ |
| Mudanças só no que o calendário pede | ✅ |
| Segue os padrões existentes | ✅ |
| Valores testados iguais aos da spec | ✅ |
| Cobertura por camada da matriz | ✅ com L2 e L4 |
| Todo teste ligado a um requisito | ✅ |
| Diretrizes | Matriz de `tasks.md`, AD-004, AD-008, AD-010 e AD-014 |

---

## Lacunas, em ordem

### L1. O README diz que a região não entra no modelo (Minor; bloqueia a T7 até ser corrigida)

- **Onde**: `README.md:102`, "Gênero, idade e região não entram no modelo; servem só para esta conferência".
- **Como reproduzir**: a UF é variável do modelo (`modelos.py:154` e `features` no registro), e a região é calculada só dela (`sql/140_auditoria.sql`). O próprio README cita a UF entre as variáveis (linha 98), e o notebook `03_resultados` explica o caso certo.
- **Efeito**: quem lê a auditoria pensa que o modelo não vê a região.
- **Correção**: "Gênero e idade não entram no modelo. A região também não entra diretamente, mas a UF, que a define, entra."

### L2. Os testes do README deixam passar trocas no texto corrido (Minor)

- **Onde**: `tests/unit/test_readme.py:169-185` e `274-333`. Basta o número existir em algum lugar do arquivo citado, e inteiros sem milhar não são lidos.
- **Efeito hoje**: nenhum, porque todos os números estão certos. O risco é numa edição futura.
- **Avisos que podem sumir**: "Esta é a segunda avaliação…" (linha 5); "Esta é a segunda" (31); "Julho de 2026 continua faltando…" (139); "De janeiro a maio de 2026…" (140).
- **Afirmações que podem se inverter**: "não se comparam" vira "se comparam" (141); "altas" vira "baixas" (143); "a mais" vira "a menos" (86); "abandona menos" vira "abandona mais" (149); "num só comando" vira "em comandos separados, com a escolha registrada antes" (189).
- **Pares que podem se trocar**: 15,5% e 14,2% (9); 0,878 e 0,875 (51); 62,0% e 58,8% (86); 58,8% e 64,8% (88); 0,819 e 0,801 (94); 18,4 e 19,6 (131).
- **Valores que podem mudar**: 17,0% por 15,5% (9); 14 por 12 arquivos (35); 613.184 por 595.775 (37); 96,4% por 96,6% (39); 98,1% por 97,2% (41); 91,1% por 91,5% (80); 0,037 por 0,027 (98); 1.903 por 30.576 (124); 21,5 por 20,3 (131); 31/05 por 30/06/2026 e 31/12 por 30/11/2025 (139); 10 por 5 minutos (167).
- **Ordem**: as subseções Calibração e Estabilidade podem trocar de lugar.
- **Correção**: em `test_frases_dos_resultados_dizem_o_que_os_csvs_dizem`, acrescentar essas frases, com os valores formatados dos CSVs. Conferir também a lista de títulos `###` e testar `NUMERO` e `existe` com um exemplo errado conhecido. Se `NUMERO` não achar nada, o teste hoje é pulado em silêncio: `empty_parameter_set_mark = "fail_at_collect"` em `pyproject.toml` resolve, conferido na cópia. Começar pelos quatro avisos e pelas inversões.

### L3. "Nada foi ajustado depois de ver o teste" ficou forte demais (Minor)

- **Onde**: `notebooks/03_resultados.ipynb`, primeira célula; em menor grau, `README.md:31`, "nada é ajustado a partir dele".
- **Motivo**: o corte mudou, e os modelos foram treinados de novo, depois de o primeiro resultado ser conhecido. O README diz isso nas limitações. O notebook conta a troca, mas não diz que ela veio depois do primeiro resultado.
- **Correção**: no notebook, "Depois deste resultado, nada foi ajustado" e "A troca foi decidida depois de o primeiro resultado ser conhecido". No README, "depois dele, nada no modelo é ajustado".

### L4. Nenhum teste prende o fim da checagem de meses ao alvo do teste (Minor)

- **Onde**: `src/projeto_a/qualidade.py:122`; `tests/integration/test_qualidade.py:135-143`.
- **Como reproduzir**: trocar `FIM_ALVO_TESTE` por `FIM_ALVO_TESTE + timedelta(days=31)` nessa chamada. Os 804 testes passam, mas a carga real pararia por causa de julho de 2026. O erro seria visível, não silencioso.
- **Correção**: um teste de `conferir_carga` com `operacoes_padrao()` sem as linhas de 07/2026, que deve terminar sem erro.

### L5. O lote B do ponta a ponta mexe também fora do alvo (Cosmetic)

- **Onde**: `tests/e2e/test_pipeline.py:263-269`.
- **Como reproduzir**: das 271 operações retiradas, 121 são posteriores a 30/06/2026. A docstring diz "só difere de A nas operações do alvo do teste".
- **Correção**: limitar o filtro a `CORTES[-1].data < data <= CORTES[-1].fim_alvo`. A regra da última operação deixa de ser necessária.

### L6. Duas afirmações sem fonte em `reports/` (Cosmetic)

- **Onde**: `README.md:145`, "Em nenhum dos cinco cortes havia compra da janela que vencesse…", e `README.md:154`, "Todas as linhas do cadastro têm país Brasil".
- **Motivo**: a primeira cita só o registro, que não traz isso. A contagem anotada em `STATE.md` é do calendário antigo. `importancia.csv` mostra peso zero, o que é compatível, mas não prova.
- **Correção**: dizer que são conferências feitas no banco e apontar `importancia.csv` na primeira.

---

## Não verificado

- A reprodução com os dados reais (T6), o código de saída e a igualdade dos arquivos: só a evidência do autor.
- As duas afirmações de L6 e a contagem de variáveis zeradas no calendário novo, porque exigem o banco real.
- `make all` em si, que não existe nesta máquina, e o download completo do zero.
- A frase de que o portal troca os arquivos todo mês.
- As lições da etapa 10 não foram gravadas em `.specs/lessons.json`: o verificador só podia escrever este arquivo. As propostas foram entregues ao coordenador.

---

## Requirement Traceability Update

A tabela de `spec.md` já trazia os requisitos como "Verified" antes desta rodada. O resultado confirma FIG-01 a FIG-03, EXE-01 a EXE-03, E2E-01 a E2E-03, DOC-01 a DOC-07 e PUB-01, este último com a ressalva acima. PUB-02 segue pendente.

## Summary

**Overall**: ✅ PASS com ressalvas para T1 a T6.
**Spec-anchored check**: 17 de 18 atendidos, 1 pendente de propósito, nenhuma cláusula vaga.
**Sensor**: 32 de 64 mutações mortas; no código, 24 de 25. As 32 sobreviventes viram L2 e L4.
**Gate**: 804 passed, 1 skipped, 0 failed.
**Próximos passos**: corrigir L1, que bloqueia a T7, fechar L2 a L4 e então seguir para a T7. O `main` precisa receber o commit `c213082` com o mesmo hash, porque o registro e o README o citam.

---

## Depois do veredito: correções

Esta seção foi escrita pelo autor da feature, e não pelo verificador, que não conferiu as correções. Vale para o commit `9587a4f`.

- **L1 corrigida.** O README diz agora que a região não entra diretamente no modelo, mas a UF, que a define, entra.
- **L2 corrigida.** `test_frases_dos_resultados_dizem_o_que_os_csvs_dizem` prende ao texto os avisos e as frases que o verificador trocou. Há testes novos para a ordem das subseções e para a leitura dos números. As 31 mutações sobreviventes de L2 (28 no README e 3 nos testes) foram repetidas numa cópia: as 31 morrem, e a cópia sem mutação passa. Trocas em outras frases ainda podem passar.
- **L3 corrigida.** O notebook diz "Depois deste resultado, nada no modelo foi ajustado" e informa que a troca de corte foi decidida com o primeiro resultado já conhecido. O README diz "depois dele nada no modelo é ajustado". Só o texto do notebook mudou. Reexecutado, ele dá as mesmas saídas, fora os identificadores aleatórios das tabelas.
- **L4 corrigida.** Um teste novo tira das operações sintéticas o mês seguinte ao alvo do teste e exige que `conferir_carga` passe. A mutação em `qualidade.py:122` morre. `qualidade.py` não mudou.
- **L5 corrigida.** O lote B só perde operações dentro do alvo do teste.
- **L6 corrigida.** O README cita `importancia.csv` e diz que as duas afirmações foram conferidas no banco.
- **Gate repetido.** 807 passed, 1 skipped (o mesmo), 0 failed: 455 unitários, 344 de integração e 8 ponta a ponta. Ruff limpo. Os hashes de `reports/` e `models/` não mudaram.
- **Lições.** Duas novas candidatas em `.specs/lessons.json`, e uma antiga registrada de novo.

---

## Nota posterior (2026-12-24, fora do relatório do Verificador)

A T7 e o PUB-02, pendentes neste relatório, foram feitos depois dele. O usuário disse "sim" no chat, e o repositório ficou público, com acesso anônimo conferido na página e no README. Antes, o teste de política de arquivos passou no `main` em `15d1e34` (https://github.com/m-marqx/projeto-a-tesouro-direto/actions/runs/51637912450). Uma busca no histórico de todas as branches, tags e pull requests não achou credencial, ZIP, modelo nem arquivo de `data/`. Quem conferiu foi a sessão que coordenou o trabalho, e não o Verificador.
