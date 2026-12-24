# 05 — Opcionais — Validation (T1 a T12)

**Veredito (T1 a T12)**: ✅ PASS na rodada 2. A primeira rodada, em `90e16f9`, reprovou pelo sensor: 21 de 72 mutações sobreviveram, e uma cláusula de OPC-05 não tinha teste. O commit `8ddd868` fechou as seis lacunas com testes, uma frase do README e dois ajustes em documentos, sem mudar `src/` nem `sql/`. Na segunda rodada, as 21 sobreviventes e 5 mutações novas morreram, e o gate passa. Nenhuma lacuna fica aberta. O que não foi conferido está no fim.

**Date**: 2026-12-24
**Spec**: `.specs/features/05-opcionais/spec.md`
**Diff range**: `5d980f6..8ddd868` (branch `feat/05-opcionais`). Rodada 1 em `90e16f9`, rodada 2 em `8ddd868`
**Verifier**: sub-agente independente (autor ≠ verificador)
**Escopo**: OPC-01 a OPC-07. OPC-08 a OPC-11 (T13 e T14, a API) esperam a decisão do usuário e não contam como lacuna.
**Método**: gate na árvore real, uma vez por rodada. Mutações em oito clones por rodada, cada um com o próprio venv e com `projeto_a.__file__` conferido, já apagados. No banco real, só consultas agregadas, em sessão somente leitura. Nenhum comando da CLI foi rodado contra o banco ou as pastas reais.

Abreviações: `con` = `tests/integration/test_congelado.py`, `sen` = `tests/integration/test_sensibilidade.py`, `senu` = `tests/unit/test_sensibilidade.py`, `men` = `tests/integration/test_mensal.py`, `menu` = `tests/unit/test_mensal.py`, `atu` = `tests/integration/test_atualizar.py`, `dow` = `tests/unit/test_download.py`, `cli` = `tests/unit/test_cli.py`, `readme` = `tests/unit/test_readme.py`. As linhas citadas são as de `8ddd868`, salvo nas mutações da rodada 1.

---

## Task Completion

A coluna "Novos" é a diferença na contagem de testes coletados entre o commit da tarefa e o anterior. O commit de correção, `8ddd868`, soma mais 10.

| Task | Status | Novos (mínimo pedido) | Notas |
| ---- | ------ | --------------------- | ----- |
| T1 | ✅ | 7 (5) | A fixture `avaliado` saiu de `test_avaliar_teste.py` para o conftest sem mudar |
| T2 | ✅ | 19 (7) | — |
| T3 | ✅ | 14 (8) | L2 fechada |
| T4 | ✅ | 3 | Números certos. L6 fechada |
| T5 | ✅ | 3 (3) | — |
| T6 | ✅ | 15 (9) | — |
| T7 | ✅ | 12 (8) | L3 fechada |
| T8 | ✅ | 7 (5) | — |
| T9 | ✅ | 20 (8) | L5 fechada |
| T10 | ✅ | 12 (10) | L3 e L4 fechadas |
| T11 | ✅ | 4 (3) | O ensaio do pg_cron só tem a nota do autor. Ver "pg_cron" |
| T12 | ✅ | 0 | Resultado conferido no banco. Tempos e disco são a palavra do autor |
| T13, T14 | ⏳ Pendente | — | Fora do escopo, à espera da decisão sobre a API |

---

## Done When

O gate de cada tarefa é a palavra do autor: rodei o gate só no HEAD de cada rodada, onde ele passa. A contagem de testes por tarefa foi conferida commit a commit, na tabela acima. Os demais itens:

| Task | Item | Evidência | Resultado |
| ---- | ---- | --------- | --------- |
| T1 | Devolve metadados, contexto, impressão e modelos | `con:44-51` — `avaliado.contexto == gravado["contexto"]` e os outros | ✅ |
| T1 | Registro ausente, sem `sha256_metricas` ou com outra impressão | `con:69` — `raises(VersaoError, match="avaliar-teste")` | ✅ |
| T1 | Outra versão pede a etapa a refazer | `con:95`, `con:106` — `match` com o comando | ✅ |
| T1 | Registro com os mesmos bytes em todos os casos | `con:52`, `con:71`, `con:97`, `con:108` — `foto(...) == antes` | ✅ |
| T1 | Fixture `avaliado`, uma vez por módulo | `tests/integration/conftest.py`, `scope="module"`, `main(["avaliar-teste"]) == 0` | ✅ |
| T2 | Cortes de treino nos dois calendários | `senu:45-50` | ✅ |
| T2 | `sobrepoe_teste` só em 12 meses | `senu:56-57` | ✅ |
| T2 | Fim do alvo de 12 meses igual ao do teste | `senu:64` | ✅ |
| T2 | Alvos por mês da compra e na data exata do fim | `senu:73-81` com `senu:98` | ✅ |
| T2 | 18 linhas, só treinos elegíveis, sem calibrador | `senu:157-159`, `senu:173-178` | ✅ |
| T2 | Variáveis e `n` iguais nas três janelas | `senu:188-190`, `senu:194` | ✅ |
| T3 | Código 0, 18 linhas, colunas; alvo de 6 meses igual ao da base | `sen:63`, `sen:72-78`, `sen:109` | ✅ |
| T3 | Taxas 3m ≥ 6m ≥ 12m, também por pessoa | `sen:97`, `sen:112-115` | ✅ |
| T3 | Sem as linhas de teste, o mesmo CSV | `sen:168-173` | ✅ |
| T3 | 0,001 recusado, 0,00005 aceito, `n` e cortes exatos | `sen:252-257`, `sen:261-263` | ✅ |
| T3 | `fim_cobertura` de 2026-06-29 | `sen:283-287`, com `sem_ajuste` | ✅ |
| T3 | Registro incompleto, sem ajuste | `sen:297-299` | ✅ |
| T3 | Nada mais muda | `sen:68-69` | ✅ |
| T3 | `all` com sete etapas | `cli:49` — `ETAPAS == ETAPAS_DO_ALL` | ✅ |
| T4 | Seis linhas reproduzem `validacao.csv`; registro igual | `readme:486-495`; o registro não aparece no diff | ✅ |
| T4 | Descritiva, com a sobreposição dos períodos | `README.md:139`, `:150`; `readme:469-482` | ✅ |
| T4 | Dois cortes de treino em 12 meses | `README.md:151`; `readme:477` | ✅ |
| T4 | Não aponta um melhor | `readme:483` — `not re.search(...)` | ✅ |
| T4 | Teste compara os números com o CSV | `readme:451-463` | ✅ |
| T5 | Padrão sem 2027; com 2027; cadastro completo; até 2026 não baixa | `dow:107-114`, `dow:136-138` | ✅ |
| T6 | Schema temporário na sessão; a fixture cria e apaga | `tests/conftest.py:24`; `men:214-216` | ✅ |
| T6 | `corte_mensal` nas datas pedidas, com `m` 12 e 17 | `menu:26-29`, `menu:40-52` | ✅ |
| T6 | Paridade das 21 variáveis, `alvo` nulo | `men:116-117` | ✅ |
| T6 | Eventos depois do corte não mudam nada | `men:165-166` | ✅ |
| T6 | Três chamadas, e a de outra conexão | `men:182`, `men:187` | ✅ |
| T6 | Trava de outra conexão recusa; a própria passa | `men:202-208` | ✅ |
| T6 | `public` e o schema histórico iguais | `men:120-121` | ✅ |
| T7 | Lote com 2027 aceito, sem ele recusado, anos restaurados | `men:237-247` | ✅ |
| T7 | ZIP renomeado sem sobras | `men:286` | ✅ |
| T7 | 4 dias aceito, 5 recusado, domingo aceito | `men:307-320`, `men:263` | ✅ |
| T7 | Mês vazio recusado; julho de 2026 só avisa | `men:337`, `men:370-371` | ✅ |
| T7 | Ano sem operação válida | `men:293` | ✅ |
| T7 | Schema histórico igual | `men:267` | ✅ |
| T8 | Calibrador e modelo na probabilidade | `menu:99-100` | ✅ |
| T8 | Decil 10 com os maiores; 1.000 e 1.005 linhas | `menu:117-121` | ✅ |
| T8 | Empate pelo bucket, em qualquer ordem | `menu:129-132` | ✅ |
| T8 | Recência pelos dias brutos | `menu:142` | ✅ |
| T8 | `genero` para antes de pontuar | `menu:148-149` | ✅ |
| T9 | O que muda e o que não muda a identidade | `menu:170-172`, `menu:185`, `menu:206` | ✅ |
| T9 | Quando `lote_vigente` é falso | `men:413`, `men:443`, `men:454` | ✅ |
| T9 | Falha entre as escritas | `men:473-476` | ✅ |
| T9 | Leitura concorrente | `men:496` | ✅ |
| T9 | No máximo uma linha de lote | `men:504`, `men:507` | ✅ |
| T10 | Primeira execução aplica; a segunda mantém o `xmin` | `atu:150-166`, `atu:173` | ✅ |
| T10 | Falha na pontuação e entre as escritas; B publicado uma vez | `atu:245-261` | ✅ |
| T10 | `risco_atual` apagada é recalculada | `atu:272-274` | ✅ |
| T10 | Corte de 2027-01-31 com os anos do experimento | `atu:392-400`, `atu:109` | ✅ |
| T10 | Portal fora e cobertura insuficiente | `atu:425-427`, `atu:438-442` | ✅ |
| T10 | Modelo incompatível antes do portal | `atu:463-465` | ✅ |
| T10 | Trava ocupada antes do portal; livre depois de falha | `atu:479-482`, `atu:111` | ✅ |
| T10 | Tudo igual por hash, em todos os casos | `atu:108` | ⚠️ O caso da trava ocupada (`atu:479`) não compara antes e depois |
| T10 | Log com arquivos e linhas, sem código de investidor | `atu:167-168`; `atu:194-200` — tirados os números permitidos, não sobra nenhum | ✅ |
| T11 | Um só comando, sem citar as tabelas publicadas | `menu:216-221` | ✅ |
| T11 | A chamada não muda o lote; a execução seguinte não grava | `atu:289-293` | ✅ |
| T11 | Ensaio do pg_cron em contêiner | Só a nota do autor no Handoff | ⚠️ Não conferido |
| T11 | README explica a rotina e a lacuna | `README.md:209-232`; `readme:595-613` | ✅ |
| T12 | Disco livre antes de começar | Só a nota do autor no Handoff | ⚠️ Não conferido |
| T12 | A primeira aplica, a segunda não grava | Logs do autor: "279460 linhas gravadas" e "nada a gravar". O lote no banco confere com o meu cálculo | ✅ pela evidência do autor |
| T12 | Histórico e arquivos iguais | As duas fotos do banco feitas pelo autor são iguais, e a minha é igual a elas. O estado de `models/` e `reports/` antes da T12 é a palavra dele | ✅ pela evidência do autor |
| T12 | Só agregados no Handoff | Leitura do diff de `.specs/STATE.md` | ✅ |

---

## Spec-Anchored Acceptance Criteria

| Requisito e resultado pedido | Evidência | Resultado |
| ---------------------------- | --------- | --------- |
| **OPC-01** exige registro concluído | `con:69` — `raises(VersaoError, match="avaliar-teste")` nos três casos; `sen:297-299` — código 1, sem ajuste | ✅ |
| **OPC-01** limites por `montar_cortes` para 3, 6 e 12 meses | `senu:29-30`, `senu:46-50` — treinos por janela, nos dois calendários | ✅ |
| **OPC-01** mesma população e mesmas 21 variáveis | `senu:178`, `senu:188-190` — `assert_frame_equal`; `senu:194` — um só `n` | ✅ |
| **OPC-01** não consulta linhas de teste | `sen:199-210` — parâmetros exatos das consultas; `sen:173` — mesmo CSV sem as linhas de teste | ✅ |
| **OPC-01** alvo é a primeira compra em (corte, limite] | `sen:109` — alvo de 6 meses igual ao de `base_modelo`; `sen:119`; `senu:98`; `sen:151-157` — limites da janela e venda, direto no SQL | ✅ |
| **OPC-02** seis candidatos, só treinos elegíveis, sem calibrador | `senu:173-178` — 18 ajustes, `calibradores == []`; `senu:203` — igual a `treinar(base).validacao` | ✅ |
| **OPC-02** não persiste nada além do CSV | `sen:68-69` — `depois == arquivos` e o banco igual | ✅ |
| **OPC-03** 18 linhas, 11 colunas, na ordem | `sen:72-78`, `sen:83-87`; `senu:153-159` | ✅ |
| **OPC-03** seis linhas de 6 meses conferidas; divergência não publica | `sen:92-94`; `sen:252-257` — captura, n, cortes e ausência; `sen:262-263` — 0,00005 aceito | ✅ |
| **OPC-03** (AC5) `sobrepoe_teste` só em 12 meses, declarado no README | `senu:56-57`; `sen:83-87`; `readme:467-482` | ✅ |
| **OPC-04** cobertura menor que o alvo: código 1, duas datas, sem ajuste | `sen:283-287`; `senu:64` — os dois alvos terminam no mesmo dia | ✅ |
| **OPC-05** (AC1) corte no último dia do mês anterior | `menu:36`, `menu:43-52` | ✅ |
| **OPC-05** (AC1) anos de 2023 ao do corte; cadastro completo | `atu:392-400`, `atu:412-413`; `dow:136-138`; `atu:109` — anos do experimento iguais | ✅ |
| **OPC-05** (AC1) identidade com dados, corte, amostra, código e modelo | `menu:165-172`, `menu:185`, `menu:206-207` | ✅ |
| **OPC-05** (AC3) reconcilia as origens; ZIP renomeado sem sobras | `men:286` — contagem por origem | ✅, testado em `carregar_lote`, e não pelo comando |
| **OPC-05** (AC3) cobertura do corte e do histórico | `men:314-320`, `men:335-337`, `men:370-371`; `atu:438-442`; `men:346-350` — com `m` 17 | ✅ |
| **OPC-05** (AC3) mesmas regras de variáveis, sem alvo futuro | `men:116-118` — 21 variáveis iguais às do experimento; `men:166` | ✅ |
| **OPC-05** (AC3) `m` e amostra do modelo de origem | `atu:376-381` — `cortes` com `m` 17, e os investidores da amostra de 20% pontuados | ✅ Fechado na rodada 2 |
| **OPC-05** (AC3) probabilidade, decil e impressão | `menu:99-101`, `menu:109`, `menu:117-121`; `atu:162-165` | ✅ |
| **OPC-05** (AC3) as duas tabelas na mesma transação; falha preserva ambas | `men:475-476`, `men:496`; `atu:245-248`, `atu:256` | ✅ |
| **OPC-05** (AC3) repetição retoma o lote em cache | `atu:252-261` — nenhum download, publicado uma vez | ✅ |
| **OPC-06** mesmo lote e saída íntegra: código 0 sem escrita | `atu:172-176` — mesmo `xmin` | ✅ |
| **OPC-06** falta a referência ou a saída: recalcula | `men:443`, `men:454`; `atu:272-274` | ✅ |
| **OPC-07** (AC4) agenda só com o recálculo; só `atualizar` confirma | `menu:216-221`; `atu:289-293`; `readme:595-619` | ✅; agendamento real só pela nota do autor |
| **OPC-07** (AC5) histórico, arquivos, modelos e registro intactos | `atu:108` — banco e arquivos iguais em cada execução; `men:120-121` | ✅ |

**Status**: 7 de 7 requisitos em escopo com evidência completa. 4 pendentes (API). Nenhuma cláusula vaga demais para conferir.

**Independent Tests.**
- **Sensibilidade**: todos os itens têm teste. Ordem por pessoa em `sen:112-115`, alvos `(1, 1, 0)`, `(1, 1, 1)` e `(0, 0, 0)` em `senu:73-75`.
- **Carga mensal**: todos os itens têm teste. A falha na pontuação e a falha entre as escritas estão em `atu:228-261`. O ZIP renomeado é testado uma camada abaixo do comando.

---

## Discrimination Sensor

### Rodada 2 (`8ddd868`)

As 21 sobreviventes da rodada 1 e mais 5, nas partes tocadas pela correção. As 21 morreram, cada uma por um teste criado ou reforçado em `8ddd868`.

| Mutações | Teste que mata |
| -------- | -------------- |
| Q1, Q2, Q3 | `sen:122` — `test_proxima_compra_nos_limites_da_janela` |
| M3 | `men:340` — `test_cobertura_vale_para_todo_o_historico_do_modelo` |
| A8, A9 | `atu:345` — `test_historico_e_amostra_sao_os_do_modelo` |
| A4 | `atu:320` — `test_codigo_que_muda_durante_a_execucao_nao_publica` |
| A5 | `atu:296` — `test_precos_de_compra_invertidos_param_antes_de_publicar` |
| A13 | `atu:180` — `test_log_so_tem_os_numeros_esperados` |
| E1, E2, E3 | `men:523` — `test_risco_atual_recusa_valor_impossivel_e_codigo_repetido` |
| D1, D4 | `men:127` — `test_populacao_sao_as_pessoas_fisicas_com_compra_nos_12_meses` |
| X1, X2, X3, X5, X6 | `readme:595` — `test_rotina_mensal_explica_o_comando_os_agendamentos_e_a_lacuna` |
| X7, X8 | `readme:444` — `test_sensibilidade_repete_o_csv_e_declara_a_sobreposicao` |

| Nova | Arquivo | O que mudou | Morta por |
| ---- | ------- | ----------- | --------- |
| Y1 | `mensal.py:286` | log com um código na execução que não grava nada | `atu:180` |
| Y2 | `mensal.py:301` | confere a versão só depois de publicar | `atu:320` |
| Y3 | `mensal.py:292` | confere o código de compra só depois de publicar | `atu:296` |
| Y4 | `sql/200:5` | última compra em vez da primeira | `sen:122` e outros |
| Y5 | `README.md:211` | volta a frase errada de L1 | `readme:595` |

**Result**: 26 de 26 mortas — ✅ PASS.

### Rodada 1 (`90e16f9`)

Cada mutação foi aplicada sozinha num clone limpo. Antes, os mesmos arquivos de teste passaram sem mutação. "Sonda" é um teste meu, só no clone: passou no código original e matou o sobrevivente. Isso mostra que o código está certo e que falta o teste.

### Sobreviventes no código e no SQL (14)

| Mutação | Arquivo | O que mudou | Sonda |
| ------- | ------- | ----------- | ----- |
| Q1 | `sql/200:10` | compra no dia do corte passa a contar (`>` → `>=`) | mata |
| Q2 | `sql/200:10` | compra no último dia do alvo deixa de contar (`<=` → `<`) | mata |
| Q3 | `sql/200:9` | venda conta como compra | mata |
| M3 | `mensal.py:108` | cobertura olha 12 meses em vez de `m` | mata |
| A8 | `mensal.py:261` | `m` fixo em 12, sem ler o contexto | mata |
| A9 | `mensal.py:291` | amostra fixa em 10, sem ler a identidade | mata |
| A4 | `mensal.py:301` | sem conferir a versão do código antes de publicar | mata |
| A5 | `mensal.py:292` | sem conferir o código de compra | mata |
| A13 | `mensal.py:303` | log mostra o último código de investidor | não escrita |
| E1 | `sql/310:6` | sem o `CHECK` da probabilidade | mata |
| E2 | `sql/310:7` | sem o `CHECK` do decil | mata |
| E3 | `sql/310:4` | sem a chave primária | mata |
| D1 | `sql/300:9` | compra no início do histórico entra em `populacao` | mata |
| D4 | `sql/300:8` | quem só vendeu entra em `populacao` | mata |

D1 e D4 não mudam o risco publicado: `sql/130:15` junta a população com `rfv`, que repete o filtro. Só a tabela auxiliar `populacao` ficaria diferente.

### Sobreviventes no README (7)

| Mutação | Linha | Troca que passou |
| ------- | ----- | ---------------- |
| X1 | 230 | "6h em Brasília" → "7h em Brasília" |
| X2 | 232 | "corte de junho de 2027" → "janeiro de 2027" |
| X3 | 221 | `0 3 10` → `0 15 10` no crontab, o que põe `atualizar` depois do pg_cron |
| X5 | 211 | "10 é o maior" → "1 é o maior" |
| X6 | 232 | "interrompe a execução" → "só gera um aviso" |
| X7 | 151 | corte "31/12/2024" → "30/06/2024" |
| X8 | 153 | "reproduzem" → "não reproduzem" |

### Mortas (51)

| Área | Mutações |
| ---- | -------- |
| `congelado.py`, `publicacao.py` | C1 aceita registro não concluído; C2 ignora `sha256_metricas` |
| `sensibilidade.py` | S1 treino elegível com `<`; S2 sobreposição com `>=`; S3 compra no fim do alvo; S4 sem conferir os 6 meses; S5 menor limite em vez do maior; S6 lê o corte de teste; S7 não confere se a base mudou; S8 outra semente; S9 grava antes de conferir |
| `sql/200` | Q4 perde quem não voltou a comprar |
| `mensal.py`, corte e carga | M1 mês errado; M2 folga de 5 dias; M4 anos não voltam após erro; M5 outra lacuna aceita; M6 ano vazio aceito; M7 sem reconciliar; M8 sem limpar o cadastro |
| `mensal.py`, `pontuar` | P1 ignora o calibrador; P2 ordena pela calibrada; P3 decil invertido; P4 sem checar colunas |
| `mensal.py`, identidade e lote | I1 sem ordenar; I2 sem `congelado.py`; I3 sem `sql/310`; I4 sem impressão; V1 ignora a soma; V2 ignora a identidade |
| `mensal.py`, `publicar_lote` | L1 `TRUNCATE`; L2 commit entre as escritas; L3 sem commit |
| `mensal.py`, `atualizar` | A1 sem trava; A2 download antes da trava; A3 trava presa no pool; A6 sem cobertura; A7 pede um ano a mais; A10 usa `data/raw`; A11 sempre recalcula; A12 log com o primeiro código |
| procedimento | R1 sem trava; R2 trava de sessão em vez de transação |
| `sql/300`, `sql/900` | D2 perde a compra no corte; D3 inclui empresas; G1 outro horário |
| `download.py` | N1 ignora `anos`; N2 filtra o cadastro por ano |
| `__main__.py`, `Makefile` | K1 data fixa; K2 `sensibilidade` dentro de `all`; K3 `atualizar` fora do Makefile |
| README | X4 número da tabela trocado |

**Sensor depth**: P0-full (integridade de dados)
**Result**: 51 de 72 mortas, 21 sobreviventes — ❌ FAIL. Sem o README: 50 de 64. As 51 não foram repetidas na rodada 2: `src/` e `sql/` não mudaram.

---

## Conferência com oráculo próprio

- **Taxas da sensibilidade.** Refeitas em SQL no banco real, sem `sql/200`: 230.898 investidores e 0,727261, 0,647909 e 0,547822, iguais ao CSV. A ordem 3m ≥ 6m ≥ 12m vale para todos, e o alvo de 6 meses é igual ao da base em todas as linhas. Por isso Q1, Q2 e Q3 são falta de teste, e não erro.
- **CSV e README.** As seis linhas de 6 meses são iguais às de `validacao.csv`, texto por texto. As três linhas da tabela do README saem dos CSVs. O boosting mostrado, `hgb_15_0.05`, é o do registro do teste.
- **`mensal.risco_atual`.** 279.460 linhas, o mesmo número de `mensal.populacao` e do meu cálculo a partir das operações. Nenhum código sobra ou falta entre as duas tabelas. Um só corte, 2026-11-30, e uma só impressão, a da última entrada do registro. Probabilidades entre 0,0003 e 0,9720, sem nulos.
- **Decis.** 27.946 investidores em cada um. A média sobe de 0,1141 no decil 1 a 0,9381 no decil 10, e as faixas não se cruzam. Média geral de 0,6524, como no Handoff.
- **Lote aplicado.** Uma linha. O md5 de `risco_atual`, os 14 arquivos do manifesto e a versão do código conferem com o estado atual.
- **Julho de 2026.** Nenhuma operação na base mensal. Em nenhum mês com dados a última operação fica a mais de 3 dias do fim, o que sustenta o limite de 4 dias.

---

## pg_cron

O ensaio do agendamento foi feito à mão pelo autor, num contêiner descartável já apagado. A única evidência é a nota no Handoff de `.specs/STATE.md`, e eu não o repeti. O que tem teste automático é o conteúdo de `sql/900` (`menu:216-221`) e a chamada do procedimento a partir de outra conexão (`men:185-188`, `atu:287-293`). É a lacuna declarada em `tasks.md`.

---

## Integridade

- **AD-010 e AD-015.** Nenhum arquivo protegido mudou: `uv.lock`, `.python-version`, `versoes.py`, `privacidade.py`, os módulos das três etapas e os SQL 0xx e 100 a 140. As versões são as da última entrada do registro. Em `reports/`, só foi criado `sensibilidade_janela.csv`.
- **Testes.** Os 808 testes de antes continuam com o mesmo nome, e entraram 126: 116 nas tarefas e 10 na correção. Nenhuma asserção foi enfraquecida. As fixtures que saíram de `test_avaliar_teste.py` são as mesmas.
- **Correção `8ddd868`.** `src/`, `sql/`, `reports/` e os arquivos protegidos não mudaram. O teste do log foi trocado por um mais rigoroso: antes procurava só códigos de 5 dígitos; agora recusa qualquer número fora de uma lista de formatos permitidos e cobre também a segunda execução. Um código só passaria no lugar de uma contagem. No teste do README, "cron.timezone", "GMT" e o comando soltos viraram frases inteiras que os contêm. O design e o campo **Where** da T11 também foram corrigidos.
- **Commits.** Doze commits de tarefa, na ordem e com a mensagem de `tasks.md`, sem linha de atribuição. Há mais dois só de documentos: `ab18ce0`, com a aprovação, e `90e16f9`, com o fechamento, que também corrige uma frase do README. O `8ddd868` corrige as lacunas da rodada 1.
- **Privacidade.** Comparei com os códigos da amostra, só por contagem, os números inteiros isolados de quatro algarismos ou mais que o diff e as mensagens de commit acrescentam. Nenhum coincide. São anos, contagens e o número de uma execução do CI. Decimais, números colados a letras, vírgula ou hífen e códigos fora da amostra não entraram na comparação. Os logs das duas execuções reais só têm nomes de arquivo e contagens.
- **Depois de cada rodada.** As 30 tabelas de `public` e `corte_2026_05` têm a contagem e o hash que o autor anotou. `reports/` e `models/` têm o mesmo sha256 de antes. Os schemas são os quatro de antes, e os clones foram apagados.

---

## Code Quality

| Princípio | Status |
| --------- | ------ |
| Código mínimo | ✅ Cerca de 550 linhas em `src/` e `sql/`; o resto é reaproveitado |
| Mudanças cirúrgicas | ✅ `download.py` ganhou um parâmetro e `publicacao.py`, só um nome público |
| Sem ampliar o escopo | ✅ |
| Segue os padrões do projeto | ✅ |
| Valores testados iguais aos da spec | ✅ |
| Cobertura por camada | ✅ L2 a L5 fechadas |
| Todo teste tem requisito | ✅ |
| Diretrizes seguidas | ✅ AD-001, AD-008, AD-010, AD-015 e a matriz de `tasks.md` |

**Coerência entre documentos.** Spec, design, tasks, README e Handoff concordam. A frase de L1, o campo `fim_alvo` de `Janela` no design e o arquivo de teste citado na T11 foram corrigidos em `8ddd868`.

---

## Edge Cases

- [x] Compra na data exata do fim do alvo (`senu:76-80`), na regra em Python, e no SQL (`sen:151-157`)
- [x] Corte num domingo, com última operação na sexta (`men:263-266`)
- [x] Em janeiro, o corte de dezembro não pede o arquivo de 2027 (`atu:411-413`)
- [x] Portal fora do ar e mês ainda não publicado (`atu:425-427`, `atu:438-442`)
- [x] Trava ocupada e trava livre depois de falha (`atu:479-483`, `atu:111`)
- [x] Leitura durante a publicação (`men:496`)

---

## Gate Check

- **Comando**: gate build de `tasks.md` (ruff, formatação e suíte inteira em partes paralelas) mais o comando de identidade. Conferi o script antes de rodar.
- **Resultado final, em `8ddd868`**: 933 passed, 0 failed, 1 skipped, de 934 coletados. Ruff limpo e identidade certa.
- **Rodada 1, em `90e16f9`**: 923 passed, 0 failed, 1 skipped, de 924.
- **Antes da feature**: 808 testes. **Depois**: 934. **Diferença**: +126.
- **Pulado**: `tests/unit/test_avaliacao_auditoria.py:206`, "um só investidor não se divide". É um caso sem sentido de um teste parametrizado, e já existia antes da feature.

---

## Lacunas

Todas eram Minor ou cosméticas e foram fechadas em `8ddd868`. Nenhuma está aberta.

| Lacuna da rodada 1 | Gravidade | Correção conferida | Estado |
| ------------------ | --------- | ------------------ | ------ |
| L1: o README dizia que todo investidor da amostra recebe um risco. São 279.460 de 3.686.907 | Minor | `README.md:211` diz "a cada pessoa física da amostra que comprou nos últimos 12 meses"; presa em `readme:598` | ✅ Fechada |
| L2: limites de `sql/200` sem teste | Minor | `sen:122-157`; Q1, Q2 e Q3 morrem | ✅ Fechada |
| L3: `m` e amostra só com o valor padrão | Minor | `atu:345-382` e `men:340-350`; M3, A8 e A9 morrem | ✅ Fechada |
| L4: duas checagens de `atualizar` e o log | Minor | `atu:296-342` e `atu:180-200`; A4, A5 e A13 morrem | ✅ Fechada |
| L5: restrições de `risco_atual` e filtros de `populacao` | Minor | `men:145-148` e `men:513-528`; E1 a E3, D1 e D4 morrem | ✅ Fechada |
| L6: frases do README que o teste não prendia | Cosmético | `readme:479-480` e `readme:598-603`; os sete X morrem | ✅ Fechada |

**Observação, sem pedido de correção.** O teste da trava ocupada (`atu:471-483`) não compara o banco e os arquivos antes e depois. Ele confere que o comando para antes do portal e do download.

---

## Requirement Traceability Update

| Requisito | Antes | Depois |
| --------- | ----- | ------ |
| OPC-01 | Done | ✅ Verified na rodada 2 |
| OPC-02 | Done | ✅ Verified |
| OPC-03 | Done | ✅ Verified |
| OPC-04 | Done | ✅ Verified |
| OPC-05 | Done | ✅ Verified na rodada 2 |
| OPC-06 | Done | ✅ Verified |
| OPC-07 | Done | ✅ Verified; agendamento real só pela nota do autor |
| OPC-08 a OPC-11 | Pending | Pending: decisão sobre a API |

`spec.md` não foi alterado por este relatório.

---

## Summary

**Overall**: ✅ Ready (T1 a T12)

**Spec-anchored check**: 7 de 7 requisitos em escopo com evidência completa, 0 cláusulas vagas, 4 pendentes de propósito
**Sensor**: 26 de 26 mortas na rodada 2, com as 21 sobreviventes da rodada 1. Nas duas rodadas, 77 mutações diferentes, todas mortas no fim
**Gate**: 933 passed, 0 failed, 1 skipped

**Não conferido**: o agendamento real do pg_cron, os tempos e o espaço em disco das execuções reais, o gate de cada tarefa e a virada para 2027 com dados reais. O CI ainda não rodou nesta branch.

**Próximo passo**: decidir sobre a API (T13 e T14) e enviar a branch para o CI rodar.

---

## Nota posterior do autor (2026-12-24, fora do relatório do Verificador)

Depois deste relatório, o commit `9ac0cbf` mudou só `tests/integration/test_atualizar.py`: o teste da trava ocupada agora compara o schema do experimento, os modelos, os relatórios e os dados brutos antes e depois. Isso resolve a linha ⚠️ da T10 ("Tudo igual por hash, em todos os casos") e a "Observação, sem pedido de correção". O Verificador não conferiu esse commit. Conferiram o gate build do autor, com 933 passed e 1 skipped, e uma execução da suíte inteira pela sessão que coordenou o trabalho, segundo ela mesma. O veredito e os achados acima ficam como o Verificador os escreveu.

---

# Fase 4: API de risco (T13 e T14)

**Veredito (T13 e T14)**: ✅ PASS na rodada 3, em `741f8c0`. Os quatro critérios de aceite têm evidência, o gate passa e todas as mutações das três rodadas estão mortas. As rodadas 1 e 2 reprovaram pelo sensor, com 8 e 3 sobreviventes; os commits `e106988` e `741f8c0` fecharam as lacunas só com testes. Resta uma pendência: o CI verde, item da T13, não pôde ser conferido, porque a branch não foi enviada.

**Date**: 2026-12-24
**Spec**: `.specs/features/05-opcionais/spec.md`, "P3: API de pontuação"
**Diff range**: `650609a..741f8c0` (branch `feat/05-opcionais`). Rodada 1 em `e0b87a8`, rodada 2 em `e106988`, rodada 3 em `741f8c0`
**Verifier**: sub-agente independente (autor ≠ verificador)
**Escopo**: OPC-08 a OPC-11
**Método**: gate na árvore real, uma vez por rodada. Mutações em seis clones na rodada 1, três na rodada 2 e dois na rodada 3, cada um com o próprio venv e com o caminho do módulo conferido, já apagados. No banco real, só leitura. Nenhum código de investidor foi impresso ou gravado.

Abreviações: `api` = `api/test_risco_api.py`, `readme` = `tests/unit/test_readme.py`. As linhas citadas são as de `e0b87a8`, salvo nas partes "Rodada 2" e "Rodada 3", que citam o próprio commit.

---

## Rodada 3 (`741f8c0`)

**Diff da correção.** `e106988..741f8c0` muda só `api/test_risco_api.py` e `tests/unit/test_readme.py`. Nenhuma asserção foi enfraquecida: a lista de códigos ausentes ganhou `"71"`, uma frase conferida ficou mais longa, e o endereço da consulta entrou na lista.

**Sensor.** As 11 mutações que tinham sobrevivido em alguma rodada morreram, e a suíte original passou em cada clone antes e depois:

| Mutação | Teste que falhou | Resultado |
| ------- | ---------------- | --------- |
| N02, código pedido que começa com um presente (F3) | `test_codigo_ausente_tem_sempre_a_mesma_mensagem[71]` | ✅ Morta |
| N07 e N08, frase sobre autenticação e porta do endereço (F4) | `test_api_no_readme_traz_o_comando_o_exemplo_e_o_aviso` | ✅ Mortas |
| A10 e A12, busca por prefixo e por sufixo (F1) | `test_codigo_ausente_tem_sempre_a_mesma_mensagem[1]` e `[2]` | ✅ Mortas |
| R10 a R15, frases do README (F2) | `test_api_no_readme_traz_o_comando_o_exemplo_e_o_aviso` | ✅ Mortas |

Não acrescentei mutações: não encontrei requisito de OPC-08 a OPC-11, nem item de "Done when" da T13 ou da T14, ainda sem teste ou conferência, fora o CI.

**Gate.** Reli o script, que agora roda menos partes ao mesmo tempo e continua cobrindo a suíte inteira da raiz, o ruff, os dois comandos do CI para `api/` e a identidade. Rodei uma vez em `741f8c0`: 934 passed, 0 failed e 1 skipped na raiz, 18 passed na API, ruff, formatação e identidade certos. O banco real ficou igual, sem nenhum `teste_api_*`.

**Uma falha anterior no gate do autor.** Antes do commit `741f8c0`, uma execução do autor, com a versão anterior do script, terminou com 933 passed, 1 failed e 1 skipped. Conferi o log. O teste que falhou foi `test_modelos_incompativeis_pedem_treinar_sem_ler_o_teste`, em `tests/integration/test_avaliar_teste.py`, com o erro 10048 do Windows ("Address already in use") ao abrir uma conexão com `127.0.0.1:5434`, enquanto as partes rodavam em paralelo. A repetição completa do autor passou, com 934 passed e 1 skipped, e a minha também. O erro foi ao conectar, e não numa conta ou numa regra do projeto, mas a causa exata não foi provada: segundo o autor, cerca de 1.000 das 16.384 portas dinâmicas estavam em `TIME_WAIT` depois. A falha pode voltar a aparecer em execuções paralelas nesta máquina.

---

## Rodada 2 (`e106988`)

**Diff da correção.** `e0b87a8..e106988` muda só `api/test_risco_api.py` e `tests/unit/test_readme.py`. Nenhuma asserção foi enfraquecida: a lista de códigos ausentes ganhou dois casos, e as frases do README que já eram conferidas ficaram iguais ou mais longas.

**Sobreviventes da rodada 1.** As oito morreram, e a suíte original passou em cada clone antes e depois:

| Mutação | Teste que falhou | Resultado |
| ------- | ---------------- | --------- |
| A10, busca por prefixo | `test_codigo_ausente_tem_sempre_a_mesma_mensagem[1]` | ✅ Morta |
| A12, busca por sufixo | `test_codigo_ausente_tem_sempre_a_mesma_mensagem[2]` | ✅ Morta |
| R10 a R15, frases do README | `test_api_no_readme_traz_o_comando_o_exemplo_e_o_aviso` | ✅ Mortas |

**Mutações novas, nos mesmos lugares:**

| Mutação | Onde | Descrição | Resultado |
| ------- | ---- | --------- | --------- |
| N01 | `risco_api.py:15` | Busca por qualquer trecho do código | ✅ Morta |
| N02 | `risco_api.py:15` | Aceita um código pedido que começa com um código presente: `:codigo LIKE codigo_investidor \|\| '%'` | ❌ Sobreviveu (F3) |
| N03 | `risco_api.py:15` | Aceita um código pedido que termina com um código presente | ✅ Morta |
| N04 | `risco_api.py:40` | Mínimo de dois algarismos | ✅ Morta |
| N05 | `README.md:254` | Decil de 0 a 9 | ✅ Morta |
| N06 | `README.md:263` | Permite trocar o endereço, mas não publicar | ✅ Morta |
| N07 | `README.md:263` | Diz que a API só mostra o risco à própria pessoa | ❌ Sobreviveu (F4) |
| N08 | `README.md:242` | Porta 8080 no endereço, que não é a do comando | ❌ Sobreviveu (F4) |

**Lacunas abertas nesta rodada, fechadas na rodada 3:**

| Lacuna | Gravidade | Correção sugerida |
| ------ | --------- | ----------------- |
| F3: F1 só foi fechada numa direção. Nenhum teste pede um código ausente que comece com um presente. Com N02, ele devolveria o risco de outra pessoa. O código atual está certo | Minor | Acrescentar `"71"` à lista de `api/test_risco_api.py:64` |
| F4: a segunda metade da frase sobre autenticação e o endereço completo da consulta não são conferidos. O texto atual está certo | Cosmético | Em `tests/unit/test_readme.py:637`, conferir a frase até "a quem souber o código.", e acrescentar o trecho ``abra `http://127.0.0.1:8000/risco/`` à lista |

Conferi as duas correções nos clones: a API passa com 18 testes, o teste do README passa, e N02, N07 e N08 morrem.

**Gate da rodada 2.** O mesmo script, rodado por mim em `e106988`: 934 passed, 0 failed e 1 skipped na raiz, 17 passed na API, ruff, formatação e identidade certos. São os mesmos números do autor. O banco real ficou igual, sem nenhum `teste_api_*`.

As seções abaixo, até "Requirement Traceability Update", são o registro da rodada 1. F1 e F2, que elas descrevem, foram fechadas por `e106988`, com a ressalva de F3, fechada por `741f8c0`.

---

## Task Completion

| Task | Status | Testes novos (mínimo pedido) | Notas |
| ---- | ------ | ---------------------------- | ----- |
| T13 | ⚠️ Parcial | 15 (9) | Falta o CI verde. Lacuna F1 no sensor |
| T14 | ✅ Itens cumpridos | 1 | Lacuna F2 no sensor |

---

## Spec-Anchored Acceptance Criteria

| Critério | Resultado definido na spec | `arquivo:linha` e asserção | Resultado |
| -------- | -------------------------- | -------------------------- | --------- |
| OPC-08 (AC1): código presente em `risco_atual` | 200 com `codigo`, `corte`, `probabilidade`, `decil` e `versao_modelo`, sem campo do cadastro | `api:58-60` — `status_code == 200` e `resposta.json() == dict(zip(campos, linha))`. A igualdade do objeto inteiro recusa qualquer campo a mais | ✅ PASS |
| OPC-10 (AC2): código fora de `risco_atual` | 404 com mensagem que não diz se o código existe na base completa | `api:66` — `(status_code, json()) == (404, SEM_RISCO)` com três códigos. A API só consulta `risco_atual`, então ela mesma não sabe a resposta | ✅ PASS, com a lacuna F1 |
| OPC-09 (AC3): não numérico ou com mais de 12 dígitos | 422 sem consultar o banco | `api:75-76` — `status_code == 422` e `conexoes == []`. `api:78-79` prova que o contador enxerga uma consulta | ✅ PASS |
| OPC-11 (AC4): banco fora | 503 sem expor a URL de conexão | `api:85-88` — `(503, INDISPONIVEL)`, e nenhum de cinco pedaços da URL no corpo ou nos cabeçalhos | ✅ PASS |

**Status**: ✅ 4 de 4 com evidência. Nenhuma cláusula vaga: a spec não fixa o texto das mensagens, mas define o que elas não podem dizer, e os testes conferem isso.

---

## Done When

| Task | Item | Evidência | Resultado |
| ---- | ---- | --------- | --------- |
| T13 | Código presente: 200 com exatamente os cinco campos | `api:58-60` | ✅ |
| T13 | Código ausente: 404 com a mesma mensagem para qualquer código | `api:63-66` | ✅ |
| T13 | `abc`, `1234567890123`, `12a`, `-1` e algarismos árabes: 422 sem consulta. Doze dígitos: aceito | `api:69-79` e `api:55` (`doze_digitos`) | ✅ |
| T13 | Banco fora e `risco_atual` inexistente: 503 sem usuário, senha, host nem porta | `api:85-88` e `api:93` | ✅ |
| T13 | Schema temporário, nunca o `mensal` real | `api:29-40`. O teste do schema padrão usa uma URL falsa (`api:100`). O banco real ficou igual (ver "Integridade") | ✅ |
| T13 | `uv.lock` da raiz igual | `git diff 650609a..e0b87a8 -- uv.lock` vazio, e identidade certa | ✅ |
| T13 | O CI roda os dois comandos | `.github/workflows/ci.yml:38-39`. Os dois passaram nesta máquina, com 15 testes | ✅ |
| T13 | O CI fica verde | Sem evidência: depende de enviar a branch, o que não era permitido | ❌ Não cumprido. Não é lacuna do código |
| T13 | Gate | Ver "Gate Check" | ✅ |
| T13 | Pelo menos 9 testes em `api/` | 15 | ✅ |
| T14 | O comando do README sobe a API em `127.0.0.1` e responde 200 a um código real | Conferido por mim. Ver "Execução com o banco real" | ✅ |
| T14 | Exemplo com valores inventados, e o texto diz isso | `readme:629` e `readme:638-640` | ✅ |
| T14 | Aviso: sem autenticação, só para demonstração local | `readme:634-635` | ✅ |
| T14 | 503 até o primeiro `atualizar` (só exigido se a T12 não tivesse sido feita) | `readme:628` | ✅ |
| T14 | Gate | Ver "Gate Check" | ✅ |

---

## Discrimination Sensor

A suíte original passou em cada clone antes e depois das mutações. Cada morte da API e do README tem um teste nomeado que falhou.

| Mutação | Onde | Descrição | Resultado |
| ------- | ---- | --------- | --------- |
| A01 a A03 | `risco_api.py:14-24` | Campo a mais, campo `decil` ausente, `versao_modelo` renomeado | ✅ Mortas |
| A04 a A06 | `risco_api.py:14` | Probabilidade e decil trocados, decil invertido, corte na data de hoje | ✅ Mortas |
| A07 a A09 | `risco_api.py:49` | 404 que cita o código, 404 que varia com o código, 200 nulo | ✅ Mortas |
| A10 | `risco_api.py:15` | Busca por prefixo: `LIKE :codigo \|\| '%'` | ❌ Sobreviveu (F1) |
| A11 | `risco_api.py:15` | Busca numérica, que ignora zeros à esquerda | ✅ Morta |
| A12 | `risco_api.py:15` | Busca por sufixo: `LIKE '%' \|\| :codigo` | ❌ Sobreviveu (F1) |
| A13 a A17 | `risco_api.py:40` | `\d`, limite de 11, limite de 13, sem padrão, padrão sem `$` | ✅ Mortas |
| A18 | `risco_api.py:40-47` | 422 decidido só depois da consulta | ✅ Morta |
| A19 a A23 | `risco_api.py:44-46` | 503 com `str(exc)`, só `OperationalError`, só `ProgrammingError`, 500 no lugar de 503, host num cabeçalho | ✅ Mortas |
| A24 | `risco_api.py:31` | `pool_pre_ping` desligado | ✅ Morta |
| A25 a A27 | `risco_api.py:12`, `:30` | `SCHEMA` em `public`, `connect_timeout` de 30, sem `search_path` | ✅ Mortas |
| C1 e C2 | `api/pyproject.toml` | Dependência nova e `httpx` retirado, sem refazer o lock | ✅ Mortas pelo `uv sync --locked` do CI |
| C3 | `sql/310_risco_atual.sql:8` | Coluna `impressao` renomeada no DDL real | ✅ Morta |
| R01 a R03 | `README.md:239` | Comando sem `--no-access-log`, com `--host 0.0.0.0`, sem `--env-file` | ✅ Mortas |
| R04 e R05 | `README.md:263` | Sem o aviso de uso local; diz que tem autenticação | ✅ Mortas |
| R06 a R09 | `README.md:236-259` | Sem "valores inventados", sem o 503 antes do `atualizar`, exemplo sem `decil`, 400 no lugar de 404 | ✅ Mortas |
| R10 | `README.md:254` | Diz que 10 é o menor risco | ❌ Sobreviveu (F2) |
| R11 | `README.md:254` | Diz que os campos do cadastro são devolvidos | ❌ Sobreviveu (F2) |
| R12 | `README.md:259` | Diz que o 404 revela se o código existe na base | ❌ Sobreviveu (F2) |
| R13 | `README.md:260` | Diz que o 422 consulta o banco | ❌ Sobreviveu (F2) |
| R14 | `README.md:263` | Convida a trocar o endereço e publicar na internet | ❌ Sobreviveu (F2) |
| R15 | `README.md:263` | Inverte a explicação do `--no-access-log` | ❌ Sobreviveu (F2) |

**Profundidade**: completa. **Resultado**: 37 de 45 mortas, 8 sobreviventes. ❌ FAIL

A27 foi rodada só com os dois testes de URL falsa. Com a suíte inteira, ela gravaria a tabela sintética fora do schema temporário. O conteúdo de `ci.yml` não é preso por nenhum teste: os dois passos foram conferidos por leitura e execução, e não entram na conta do sensor.

---

## Execução com o banco real

Subi a API com o comando copiado do README, com o banco real só para leitura:

- 20 códigos reais responderam 200, com as cinco chaves e com todos os valores iguais aos da tabela. O tempo mediano foi de 4 ms.
- Um código ausente de 12 dígitos e o `999999999999` do README responderam 404 com a mesma mensagem.
- `abc` e um código de 13 dígitos responderam 422.
- A única escuta na porta 8000 era `127.0.0.1`.
- A saída do servidor não tem nenhum dos códigos consultados nem o caminho `/risco/`.
- A impressão devolvida em `versao_modelo` está na última entrada de `reports/teste_registro.json`, como o README afirma.
- O servidor foi parado, e a porta ficou fechada.

---

## Integridade

- `src/`, `sql/`, `reports/`, `pyproject.toml`, `uv.lock` e `.python-version` não mudaram no intervalo. Isso inclui `versoes.py`, `privacidade.py`, `mensal.py`, `congelado.py` e `download.py` (AD-015).
- Entre antes e depois do sensor, os schemas e a lista de tabelas de cada um ficaram iguais, e nenhum `teste_api_*` sobrou. O md5 de `mensal.risco_atual`, recalculado, é o gravado em `ultimo_lote_aplicado`, com 279.460 linhas.
- Os números de 9 a 12 dígitos no diff são só `123456789012` e `999999999999`, inventados: os códigos reais da tabela têm de 2 a 8 dígitos. A única URL com senha no código novo é a falsa do teste.

---

## Code Quality

| Princípio | Status |
| --------- | ------ |
| Código mínimo | ✅ 52 linhas em `risco_api.py` |
| Mudanças cirúrgicas | ✅ |
| Sem ampliar o escopo | ✅ |
| Segue os padrões do projeto | ✅ Projeto `uv` próprio (AD-015), DDL real nos testes |
| Valores testados iguais aos da spec | ✅ |
| Cobertura por camada | ⚠️ 200, 404, 422 e 503 cobertos; falta a busca exata (F1) |
| Todo teste tem requisito | ✅ Os testes da conexão padrão e da reconexão vêm do design |
| Diretrizes seguidas | ✅ AD-008, AD-010, AD-015 e a matriz de `tasks.md` |

---

## Edge Cases

- [x] Zero à esquerda não encontra o código sem o zero (`api:63`, `07`)
- [x] Quebra de linha no fim do código (`api:69`, `7%0A`)
- [x] Tabela ainda inexistente (`api:91-93`)
- [x] Conexão derrubada pelo banco entre duas consultas (`api:112-123`)
- [ ] Código ausente que é pedaço de um código presente: o código responde certo, mas nenhum teste confere (F1)

---

## Gate Check

- **Comando**: gate build de `tasks.md` em partes paralelas, os dois comandos do CI para `api/` e o comando de identidade. Li o script antes de rodar, e ele cobre os quatro.
- **Raiz**: 934 passed, 0 failed, 1 skipped. Ruff limpo, formatação certa e identidade certa.
- **API**: 15 passed, 0 failed, 0 skipped, com um aviso de obsolescência do `httpx` no `TestClient`.
- **Antes da fase**: 933 passed e 1 skipped na raiz, nenhum teste em `api/`. **Diferença**: +1 na raiz e +15 na API. Nenhum teste foi retirado ou enfraquecido.
- **Pulado**: o mesmo caso de `tests/unit/test_avaliacao_auditoria.py` descrito na primeira parte.

---

## Lacunas

| Lacuna | Gravidade | Correção sugerida |
| ------ | --------- | ----------------- |
| F1: nenhum teste prende a busca exata do código. Com busca por prefixo ou sufixo, um código ausente devolveria o risco de outra pessoa, e a suíte passaria. O código atual está certo | Minor | Acrescentar `"1"` e `"2"` à lista de `api/test_risco_api.py:63`. Conferido num clone: a suíte passa com 17 testes, e A10 e A12 morrem |
| F2: seis frases do README sobre privacidade e significado podem ser invertidas sem o teste falhar. O texto atual está certo | Cosmético | Acrescentar as frases de `README.md:254`, `:259`, `:260` e `:263` à lista de `tests/unit/test_readme.py:625` |
| CI verde sem evidência | Pendência, não é do código | Enviar a branch, com a autorização do usuário |

---

## Requirement Traceability Update

| Requisito | Resultado desta verificação |
| --------- | --------------------------- |
| OPC-08 | ✅ Critério cumprido |
| OPC-09 | ✅ Critério cumprido |
| OPC-10 | ✅ Critério cumprido; falta fechar F1 no teste |
| OPC-11 | ✅ Critério cumprido |

`spec.md` não foi alterado por este relatório.

---

## Summary

**Overall**: ✅ Ready (T13 e T14), com o CI verde pendente do envio da branch

**Spec-anchored check**: 4 de 4 critérios com evidência, 0 cláusulas vagas
**Sensor**: 11 de 11 mortas na rodada 3. Nas três rodadas, 53 mutações diferentes, todas mortas no fim
**Gate**: raiz com 934 passed, 0 failed, 1 skipped; API com 18 passed. Uma execução anterior do autor teve 1 falha de conexão, descrita na "Rodada 3"

**Não conferido**: o CI no GitHub, a API com o contêiner do banco parado de verdade (o 503 foi conferido com um endereço sem servidor e com a tabela ausente), várias consultas ao mesmo tempo, uma consulta durante a publicação de um lote e o uso em Linux. O gate de cada tarefa no próprio commit é a palavra do autor: rodei o gate só em `e0b87a8`, `e106988` e `741f8c0`. A causa exata do erro 10048 também não foi provada. A execução com o banco real é da rodada 1; os dois commits de correção não mudaram a API nem o README.

**Próximo passo**: enviar a branch, com a autorização do usuário, e conferir o CI.

---

## Nota posterior (2026-12-24, fora do relatório do Verificador)

Depois deste relatório, a branch foi enviada e o pull request 7 foi aberto. O CI rodou no Linux em `1ffe1ee` e ficou verde: 934 passed e 1 skipped na raiz e 18 passed na API (https://github.com/m-marqx/projeto-a-tesouro-direto/actions/runs/51631156131). Isso resolve a pendência "CI verde" da T13 e o "CI ainda não rodou" do relatório da T1 à T12. Quem conferiu foi a sessão que coordenou o trabalho, e não o Verificador. O veredito e os achados acima ficam como ele os escreveu.
