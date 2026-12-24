# 04 — README e publicação — Validation

**Veredito (T1 a T6)**: ✅ PASS. Não há lacuna acima de Minor. Os 17 requisitos em escopo têm evidência, e todos os números do README conferem com os CSVs. Dez mutações sobreviveram: uma num teste de tempos e nove no texto do README. A T7 (PUB-02) está pendente de propósito, à espera do "sim" do usuário. Três mutações do teste ponta a ponta não rodaram, porque o Docker travou.

**Date**: 2026-12-23
**Spec**: `.specs/features/04-readme-publicacao/spec.md`
**Diff range**: `266cca0..e4a5308` (branch `feat/04-readme-publicacao`), só o que está em commit
**Verifier**: sub-agente independente (autor ≠ verificador)
**Método**: mutações em cópias descartáveis, oráculo próprio para os números do README e leitura do clone da T6. Nenhum comando `python -m projeto_a` foi rodado sobre os dados, o banco ou as pastas reais.

Abreviações: `all` = `tests/unit/test_all.py`, `pub` = `tests/unit/test_publicacao.py`, `fig` = `tests/unit/test_figuras.py`, `readme` = `tests/unit/test_readme.py`, `e2e` = `tests/e2e/test_pipeline.py`.

---

## Ambiente: contêiner criado pelo verificador e queda do Docker

- **Eu criei o contêiner `verificador-f04-pg`** (imagem `postgres:17`, `127.0.0.1:55439`, dados em memória, `--rm`). Motivo: o teste ponta a ponta lê `public.metadados_pipeline` do banco de `DATABASE_URL`, e o verificador não podia ler o schema `public` do `projeto_a`.
- **O gate rodou inteiro nesse contêiner, e não no `projeto-a-db`.** Nada meu fez login nem consulta no `projeto-a-db`. Já com o Docker travado, testei se as portas 5434 (`projeto-a-db`) e 5433 (contêiner de outro projeto) respondiam, só com o primeiro pacote do protocolo, sem usuário nem senha. As duas deram timeout.
- **O Docker travou depois do gate**, durante a primeira execução ponta a ponta das cópias. A causa não foi apurada. O meu contêiner pode ter contribuído: os dados ficavam na memória da máquina virtual, sem limite de tamanho.
- Tentei encerrar só o meu contêiner com `docker kill`. O comando estourou o tempo, e o contêiner ainda aparecia ativo na última consulta. O pedido pode ser atendido quando o Docker voltar; por causa do `--rm`, ele some ao parar. Se ainda existir, pode ser removido: não guarda nada útil.

---

## Task Completion

| Task | Status | Notas |
| ---- | ------ | ----- |
| T1 | ✅ | Cinco PNGs sem banco (`fig:98`), CSV ausente (`fig:125`), supressão (`fig:180`, `fig:210`, `fig:240`) |
| T2 | ✅ | Ordem, isolamento, tempos, manifesto, falha em cada etapa e em cada troca de arquivo. Um teste fraco (G1) |
| T3 | ✅ | 8 testes ponta a ponta passam. CI verde em `d3728d8`. O último commit, `e4a5308`, só muda a spec e ainda não estava no GitHub |
| T4 | ✅ | Os arquivos de `reports/` e `models/` que existiam antes da T4 são iguais aos da cópia de segurança, normalizadas as quebras de linha dos relatórios. As três versões do código são as do registro. Nenhum dado bruto ou modelo no git |
| T5 | ✅ | README e licença conferidos. Os testes do texto têm pontos cegos (G2) |
| T6 | ✅ | Registro do Handoff confirmado no clone, com as ressalvas de "Não verificado" |
| T7 | ⏳ Pendente | Exige o "sim" do usuário e as features 02 a 04 no `main`. O repositório está privado |

---

## Spec-Anchored Acceptance Criteria

| Requisito e cláusula | Evidência | Resultado |
| -------------------- | --------- | --------- |
| **FIG-01** 5 PNGs só dos CSVs e de `CORTES`, sem banco | `fig:109-115` — `main(["figuras"]) == 0`, nomes `== NOMES`, com `criar_engine` e `psycopg.connect` proibidos | ✅ |
| **FIG-02** CSV ausente: código 1, arquivo e comando | `fig:131-136` — `== 1`, `nome in erro`, comando no erro, nenhuma figura gravada | ✅ |
| **FIG-03** captura por k, três modelos e acaso | `fig:166-177` — alturas, posição e linha em `[5, 10]` | ✅ |
| **FIG-03** calibração com diagonal | `fig:190-192` — pontos `== esperado`, diagonal `(0,0)-(100,100)` | ✅ |
| **FIG-03** cortes: histórico, alvo e papel | `fig:145-153` | ✅ |
| **FIG-03** estabilidade; pendente não vira zero | `fig:199-207` | ✅ |
| **FIG-03** KM com IC, quatro horizontes, só elegíveis | `fig:215-237` | ✅ |
| **FIG-03** nenhum grupo elegível: aviso | `fig:248-250` — "Dados suprimidos", sem linhas | ✅ |
| **FIG-03** títulos e eixos em português | `fig:265-287` | ✅ |
| **EXE-01** ordem das 7 etapas em pastas próprias | `all:169-177` — `rodadas == ETAPAS`, nenhuma saída nas pastas públicas | ✅ |
| **EXE-01** para no primeiro erro, com o código | `all:226-229` — `== 1`, `rodadas == ETAPAS[:i + 1]`, nas 7 etapas | ✅ |
| **EXE-01** falha preserva o conjunto, inclusive na promoção | `all:236`; `pub:127-128` (8 trocas × 2 estados do registro); `pub:147` (queda do processo) | ✅ |
| **EXE-01** registro separado; entrada incompleta e retomável | `all:233`, `all:267`; `pub:193-195` | ✅ |
| **EXE-01** (AC4) `--nova-avaliacao` só se informada | `all:172`, `all:255`, `all:268` | ✅ |
| **EXE-01** (AC4) contexto recusado não altera nada | `all:253-257`; `e2e:277-279` — hashes `== publicado` | ✅ |
| **EXE-02** uma linha por etapa e `total_sem_download` | `all:190-195`; `e2e:207-213` | ✅ |
| **EXE-02** início do total | `all:199` — não distingue o certo do errado | ⚠️ G1 (o código está certo) |
| **EXE-02** manifesto da carga efetiva | `all:206`, com o manifesto bruto trocado no meio; `e2e:203` | ✅ |
| **EXE-02** registro concluído só ao publicar | `pub:102-113`, `pub:127-128` | ✅ |
| **EXE-03** pula `baixar`, com zero segundos | `all:211-214` | ✅ |
| **EXE-03** ZIP ou manifesto ausente, hash divergente: código 1 antes de tocar em tabelas e saídas | `e2e:244-249` — fotos dos arquivos e das tabelas iguais | ✅ |
| **E2E-01** pipeline em subprocesso, código 0, saídas completas | `e2e:186`, `e2e:194-217` | ✅ |
| **E2E-01** (AC4) B recusado, autorizado com falha e retomado uma vez | `e2e:277-311` | ✅ |
| **E2E-02** figuras do README existem na saída | `e2e:223` com `e2e:194-201`; `readme:274-281` | ✅ |
| **E2E-03** schema apagado com ou sem erro; `public` e pastas reais intactos | `e2e:189-190`; `e2e:313-323` | ✅ |
| **DOC-01** primeiro parágrafo | `readme:118`; cenário da recência vencedora em `readme:121-134` | ✅ |
| **DOC-02** ordem das seções | `readme:161` — `== SECOES`; a ordem dentro de Resultados foi conferida por leitura | ✅ |
| **DOC-03** número cita o arquivo de origem | `readme:171-185`; conferência completa abaixo | ✅ (teste parcial, G2) |
| **DOC-04** limitações | `readme:290-309`, `readme:137-157`; item a item abaixo | ✅ |
| **DOC-05** glossário | `readme:314-327` — os 12 termos | ✅ |
| **DOC-06** como reproduzir | `readme:330-348`; explicações conferidas por leitura (`README.md:155-188`) | ✅ |
| **DOC-07** ODbL 4.3 e 4.6(b); MIT | `readme:351-363` | ✅ |
| **PUB-01** clone e reprodução | Ver "Reprodução (T6)"; versão imune ao README em `tests/unit/test_versoes.py:47` | ✅ com ressalvas |
| **PUB-02** repositório público | — | ⏳ Pendente (T7) |

**Status**: 17 de 18 requisitos atendidos, 1 pendente de propósito. Nenhuma cláusula vaga demais para conferir.

---

## README

**Números.** O oráculo recalculou as frases do texto a partir dos CSVs: as 29 conferem. As tabelas também conferem, por leitura e por `readme:188-269`. Os décimos 2 a 6 são exatamente os que passam de 0,05, e o máximo é o do terceiro. Os arquivos citados são os certos. O arredondamento está correto nos casos de fronteira.

**DOC-04, item a item.** Data de extração (`README.md:143`), 17 meses de histórico (144), vencimento sem recompra (145), janela de 6 meses (146), valores positivos (147), só códigos ligados e a taxa dos sem cadastro, com mais de 100 investidores (148), amostra (149), código de compra (150), não causal (151), entradas do registro (140), recalibração e desvio no teste (86, 88 e 142), supressões (119, 125 e 152). Todos presentes.

**Julho de 2026.** Confirmado no ZIP, contando só linhas por mês: 1.730.044 em junho, nenhuma em julho e 1.556.629 em agosto.

**Privacidade.** Nenhum valor suprimido aparece no README ou nas figuras. As taxas por região seguem as 3 casas de AD-014. O README não permite deduzir taxa que os CSVs já não permitam.

**Causalidade.** Nenhuma afirmação causal. O texto nega a causa no canal, na importância e nas limitações.

**Licença.** O aviso nomeia as duas bases e a ODbL, como pede a seção 4.3. O código é apresentado como o método, como permite a 4.6(b).

**Figuras.** Os cinco PNGs foram abertos. Os valores escritos em `captura` e `km` são os dos CSVs, e as curvas de `calibracao` e `estabilidade` seguem os pontos. Acaso, diagonal, IC e papéis estão visíveis.

---

## Reprodução (T6), lida no clone

- HEAD do clone em `6868a24`. Esse commit já trazia os CSVs, as cinco figuras, os tempos, o manifesto e o registro, sem `data/` nem `models/`.
- Todos os arquivos de `reports/` são iguais aos versionados, menos `tempos.csv`. O registro só difere nas quebras de linha. Os dois arquivos de `models/` são idênticos.
- Contexto e impressão do manifesto de modelos iguais aos do registro, que tem uma entrada. `validacao.csv` e `metricas_teste.csv` passam com `atol=1e-4`, `rtol=0`.
- Tempo sem download: 613,9 s, como registrado. O README publica os 642,0 s da T4.

---

## Discrimination Sensor

Cada mutação rodou numa cópia própria de `src/`, `sql/`, `tests/`, `reports/` e README. Antes de cada uma, o script confirmou que `projeto_a.__file__` estava dentro da cópia. Sem mutação, os 115 testes passam. Uma primeira rodada, com 8 processos ao mesmo tempo que o gate, teve falhas em dois testes sem relação com as mutações. Ela foi descartada e refeita com 3 processos.

| Mutações | Arquivo | Resultado |
| -------- | ------- | --------- |
| Não apagar arquivo novo ao desfazer; ignorar entrada concluída; não concluir o registro; gravar a lista depois das trocas; limpar as cópias cedo demais | `publicacao.py` | ✅ 5 mortas |
| Promover o registro; não restaurar na falha; reaproveitar sobras; concluir antes das trocas; deixar os modelos fora | `publicacao.py` | ✅ 5 mortas |
| Trocar a ordem das etapas; gravar direto no destino; seguir após erro; devolver 0 no erro; não recuperar no início; não restaurar `REPORTS_DIR` | `__main__.py` | ✅ 6 mortas |
| `--nova-avaliacao` sempre ou nunca repassada; conclusão não adiada; `--sem-download` ainda baixa; total soma `baixar`; manifesto copiado do bruto | `__main__.py` | ✅ 6 mortas |
| Início do total tirado de `baixar` | `__main__.py:154` | ❌ Sobreviveu (G1) |
| Suprimidos na calibração e no KM; pendente vira zero; linha `todos` como faixa; comando errado; sem conferência prévia; acaso errado; KM vazio sem aviso; rótulos trocados | `figuras.py` | ✅ 9 mortas |
| Captura do resumo; sem 4.6(b); número na linha suprimida; número inexistente; seções trocadas; imagem retirada | `README.md` | ✅ 6 mortas |
| Troca entre canais; 11 vira 9 grupos; troca entre homens e mulheres; KM de 365 no lugar de 180 dias; décimos errados; tempo de outra etapa | `README.md:86,121,123,131,133,166` | ❌ 6 sobreviveram (G2) |
| Afirmar causa no canal; retirar "Um só teste"; retirar a taxa dos sem cadastro | `README.md:131,139,148` | ❌ 3 sobreviveram (G2) |

**Unitárias**: 47 mutações, 37 mortas, 10 sobreviventes. No código, 31 de 32 mortas. No README, 6 de 15.

**Ponta a ponta: pendentes por causa da queda do Docker.** Não rodaram: tabela criada em `public`, modelos fora da publicação e `--nova-avaliacao` sempre ligada. As duas últimas morreram nos testes unitários, mas isso não diz o que o teste ponta a ponta faria. A execução de controle (`e0`) falhou só por timeout de conexão e não conta como resultado. A detecção de tabela nova em `public` fica sem prova por mutação.

---

## Gate Check

| Parte | Resultado |
| ----- | --------- |
| `ruff check` e `ruff format --check` | Limpos, 92 arquivos |
| Unitários (`-m "not integration"`) | 452 passed, 1 skipped |
| Integração, `test_avaliar_teste.py` | 142 passed |
| Integração, demais arquivos | 198 passed |
| Ponta a ponta (`-m e2e`) | 8 passed |
| **Total** | **800 passed, 1 skipped, 0 failed** (801 testes) |

- **Skip**: `tests/unit/test_avaliacao_auditoria.py:206`, "um só investidor não se divide". O caso não existe para um grupo de uma pessoa.
- **Contagem**: 686 testes antes da feature e 801 depois (+115). Foi retirado um teste, `test_comando_nao_implementado_sai_com_2`, porque `figuras` e `all` passaram a existir.
- **Pastas reais**: os 23 arquivos de `reports/` e `models/` têm os mesmos hashes antes e depois.

---

## Code Quality

| Princípio | Status |
| --------- | ------ |
| Código mínimo, sem abstração ou opção a mais | ✅ |
| Mudanças só no que a feature pede | ✅ Nenhum arquivo de cálculo de AD-010 mudou |
| Segue os padrões existentes | ✅ |
| Valores testados iguais aos da spec | ✅ com G1 |
| Cobertura por camada da matriz | ✅ com G2 |
| Todo teste ligado a um requisito | ✅ |
| Diretrizes | Matriz de `tasks.md` e AD-008, AD-010 e AD-014 |

---

## Lacunas, todas Minor

### G1. O teste do início do total não distingue o certo do errado (EXE-02)

- **Onde**: `tests/unit/test_all.py:199`; código em `src/projeto_a/__main__.py:154`.
- **Como reproduzir**: trocar `tempos[1]` por `tempos[0]`. Os 115 testes passam, porque as etapas falsas começam todas no mesmo segundo.
- **Efeito hoje**: nenhum. No clone, o total começa às 01:03:29, como `carregar`, e `baixar` às 01:03:26.
- **Correção**: simular também `datetime.now` com um horário por etapa.

### G2. Os testes não prendem o texto corrido do README ao lugar certo (DOC-03, DOC-04)

- **Onde**: `tests/unit/test_readme.py:169-185` e `290-309`.
- **Como reproduzir**: trocar "66,3% contra 51,9%" por "51,9% contra 66,3%" em `README.md:131`, ou "11 dos 13" por "9 dos 13" em `README.md:121`. Os testes passam: basta o número existir em algum lugar do arquivo citado, e inteiros sem milhar não são lidos.
- **Efeito hoje**: nenhum, porque todos os números estão certos. O risco é numa edição futura, por exemplo com dados novos.
- **Correção**: conferir as frases de canal, auditoria, KM, décimos e tempos com valores formatados dos CSVs, como já faz `faltas_no_resumo`. Para a causalidade, exigir a frase que a nega.

### G3. "O ganho sobre a recência é seguro" diz mais do que a evidência (DOC-04)

- **Onde**: `README.md:9`.
- **Motivo**: o IC cobre só a variação entre investidores num único corte, como a própria limitação de `README.md:139` explica.
- **Correção**: por exemplo, "O IC do ganho sobre a recência não inclui zero, mas o ganho é pequeno".

---

## Não verificado

- As três mutações ponta a ponta, pela queda do Docker.
- O teste ponta a ponta contra o banco real: no meu contêiner, o schema `public` estava vazio, como no CI.
- Que o banco da T6 estava vazio: ele foi apagado. É só o que diz o Handoff.
- `make all` em si: não há `make` nesta máquina. Pela leitura do `Makefile`, o alvo chama o mesmo comando.
- O download completo do zero e a frase de que o portal troca os arquivos todo mês.
- A causa das falhas da primeira rodada de mutações, descartada, e a da queda do Docker.
- As lições da etapa 10 do procedimento não foram gravadas em `.specs/lessons.json`: o verificador só podia escrever este arquivo.

---

## Requirement Traceability Update

`spec.md` ainda traz os 18 requisitos como "In Tasks". Proposta: FIG-01 a FIG-03, EXE-01 a EXE-03, E2E-01 a E2E-03, DOC-01 a DOC-07 e PUB-01 como verificados; PUB-02 pendente.

## Summary

**Overall**: ✅ PASS para T1 a T6, com três ajustes Minor. A feature só termina com a T7.

---

## Depois do veredito: correções e mutações pendentes

Esta seção foi escrita pelo autor da feature, e não pelo verificador. Vale para o commit `1702bde`.

- **G1 e G2 corrigidas.** O teste dos tempos dá um horário a cada etapa. Um teste novo, `test_frases_dos_resultados_dizem_o_que_os_csvs_dizem`, prende as frases do README aos valores dos CSVs. As 10 mutações que tinham sobrevivido foram repetidas com o script do verificador: as 10 morrem, e a cópia sem mutação passa com 116 testes.
- **G3 corrigida.** O README agora diz: "O ganho sobre a recência é pequeno, mas o IC dele exclui zero".
- **Mutações ponta a ponta.** Rodaram depois que o Docker foi reiniciado, cada uma num banco próprio, já apagado. O controle passa com 8 testes. As três morrem: tabela criada em `public`, modelos fora da publicação e `--nova-avaliacao` sempre ligada.
- **Gate repetido.** 801 passed, 1 skipped (o mesmo), 0 failed: 453 unitários, 142 e 198 de integração e 8 ponta a ponta, desta vez no `projeto-a-db`. Ruff limpo. CI verde em `1702bde`. Os hashes de `reports/` e `models/` não mudaram.
- **Contêiner do verificador.** `verificador-f04-pg` sumiu quando o Docker reiniciou.
- **Lições.** Duas gravadas como candidatas em `.specs/lessons.json`.
