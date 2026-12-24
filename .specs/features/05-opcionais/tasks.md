# 05 — Opcionais — Tasks

## Execution Protocol (MANDATORY -- do not skip)

Implement these tasks with the `tlc-spec-driven` skill: **activate it by name and follow its Execute flow and Critical Rules.** Do not search for skill files by filesystem path. The skill is the source of truth for the full flow (per-task cycle, sub-agent delegation, adequacy review, Verifier, discrimination sensor).

**If the skill cannot be activated, STOP and tell the user — do not proceed without it.**

---

**Design**: `.specs/features/05-opcionais/design.md`
**Status**: T1 a T14 feitas em 2026-12-24, as duas últimas depois de o usuário decidir a favor da API no mesmo dia. Falta só ver o CI verde, que depende do envio da branch (escrito em 2026-12-23; datas refeitas no mesmo dia para o corte de teste em 2025-12-31, AD-004)

---

## Test Coverage Matrix

> Generated from codebase, project guidelines, and spec — confirm before Execute. Guidelines found: AD-001, AD-008, AD-010, `tests/integration/conftest.py` (sem `DATABASE_URL` os testes falham, não são pulados) e o CI em `.github/workflows/ci.yml`.

| Code Layer | Required Test Type | Coverage Expectation | Location Pattern | Run Command |
| ---------- | ------------------ | -------------------- | ---------------- | ----------- |
| Funções puras (`montar_janelas`, `rotular`, `comparar_janelas`, `corte_mensal`, `pontuar`, `identidade`) | unit | Todos os ramos; os dois calendários; limites de data | `tests/unit/test_sensibilidade.py`, `tests/unit/test_mensal.py` | `uv run pytest -m "not integration" -q` |
| Download (`download`) | unit (portal falso) | Anos padrão inalterados; anos até 2027 | `tests/unit/test_download.py` | `uv run pytest -m "not integration" -q` |
| SQL, cascas com banco e CLI (`congelado`, `rodar_sensibilidade`, `mensal`) | integration | 1:1 com OPC-01 a OPC-07; falhas e retomada; histórico intacto | `tests/integration/test_congelado.py`, `test_sensibilidade.py`, `test_mensal.py`, `test_atualizar.py` | `uv run pytest -m integration -q` |
| `sql/900_agenda.sql` | unit (conteúdo) + integration (`CALL` do procedimento) | Um só comando, só o recálculo | `tests/unit/test_mensal.py`, `tests/integration/test_mensal.py` | `uv run pytest -q` |
| API (`api/`) | integration (`TestClient` e tabela sintética) | OPC-08 a OPC-11: 200, 404, 422 e 503 | `api/test_risco_api.py` | `uv run --project api pytest api -q` |
| README | unit | Seções novas e números iguais aos do CSV | `tests/unit/test_readme.py` | `uv run pytest -m "not integration" -q` |
| Execução com dados reais | none | — (conferência à mão, registrada no Handoff) | — | gate build |

**Lacuna declarada:** o agendamento real do pg_cron não tem teste automático. A extensão não existe na imagem `postgres:17` do CI, e o projeto não pula testes. A T11 confere o agendamento à mão num contêiner descartável.

## Parallelism Assessment

> Generated from codebase — confirm before Execute.

| Test Type | Parallel-Safe? | Isolation Model | Evidence |
| --------- | -------------- | --------------- | -------- |
| unit | Yes | Funções puras, `tmp_path`, portal falso em porta livre | `tests/conftest.py`, `tests/fixtures/portal_falso.py` |
| integration | No | Um PostgreSQL; schema por sessão com `TRUNCATE` entre os testes | `tests/integration/conftest.py` |
| API | No | Schema temporário no mesmo PostgreSQL | T13 |

## Gate Check Commands

> Generated from codebase — confirm before Execute.

| Gate Level | When to Use | Command |
| ---------- | ----------- | ------- |
| Quick | Tasks só com testes unitários | `uv run pytest -m "not integration" -q` |
| Full | Tasks com integração (exige `DATABASE_URL`) | `uv run pytest -q` |
| API | Tasks em `api/` (exige `DATABASE_URL` no ambiente) | `uv run --project api --env-file .env pytest api -q` |
| Build | Fim de fase | `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` |
| **Identidade** | **Toda task que altera código, SQL ou dependência, antes do commit** | `uv run python -c "import json; from projeto_a.versoes import versao_etapa; p = json.load(open('reports/teste_registro.json', encoding='utf-8'))[-1]['contexto']['pipeline']; assert p == {f'versao_{e}': versao_etapa(e) for e in ('carga', 'base', 'modelagem')}"` |

O comando de identidade passou em 2026-12-23, com a segunda avaliação (`c213082`) como última entrada do registro. Se ele falhar, a task mexeu num arquivo de AD-010: desfazer a mudança, nunca usar `--nova-avaliacao` para contornar.

---

## Execution Plan

Pré-requisito: T1 a T6 da feature 04 concluídas, inclusive o README reescrito para a segunda avaliação. A publicação (T7 da feature 04, ainda aberta) também era pré-requisito, mas em 2026-12-24 o usuário mandou executar a feature 05 antes dela. As fases 2 e 3 são independentes: qualquer uma pode ser feita sozinha depois da fase 1.

### Phase 1: Base comum (Sequential)

```
T1
```

### Phase 2: Sensibilidade, RF13 (Sequential)

```
T1 → T2 → T3 → T4
```

### Phase 3: Carga mensal, RF15 (Sequential)

```
T1 → T5 → T6 → T7 → T8 → T9 → T10 → T11 → T12
```

### Phase 4: API, RF16 (Sequential, liberada pelo usuário em 2026-12-24)

```
T9 → T13 → T14
```

A fase 4 dependia da decisão do usuário sobre a API. A decisão de 2026-12-24 foi a favor: o projeto entrega a API além do relatório.

---

## Task Breakdown

### T1: Modelos congelados

**What**: `carregar_avaliado` e `entrada_concluida` pública.
**Where**: `src/projeto_a/congelado.py`, `src/projeto_a/publicacao.py` (modify), `tests/integration/conftest.py` (modify), `tests/integration/test_congelado.py`
**Depends on**: None (feature 04 concluída)
**Reuses**: `avaliacao_teste.carregar_modelos`, `ler_registro`
**Requirement**: OPC-01, OPC-05

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Com o registro concluído, devolve os metadados, o contexto, a impressão e os modelos da última avaliação
- [x] Registro ausente, com `sha256_metricas` vazio ou com outra impressão: `VersaoError` que cita `avaliar-teste`
- [x] Base ou modelos de outra versão: recusa, com a etapa a refazer
- [x] Os bytes do registro são iguais antes e depois, em todos os casos
- [x] A fixture `avaliado` do conftest roda `avaliar-teste` uma vez por módulo sobre `pronto`
- [x] Gate check passes: `uv run pytest -q` e o comando de identidade
- [x] Test count: anteriores + pelo menos 5 novos pass

**Tests**: integration
**Gate**: full
**Commit**: `feat(congelado): load frozen models only from a completed evaluation`

---

### T2: Janelas, rótulos e comparação

**What**: `JANELAS`, `Janela`, `montar_janelas`, `rotular` e `comparar_janelas`.
**Where**: `src/projeto_a/sensibilidade.py`, `tests/unit/test_sensibilidade.py`
**Depends on**: T1
**Reuses**: `cortes.montar_cortes`, `treino.ajustar`, `treino._descrever`, `treino._medir`, `modelos.CANDIDATOS`
**Requirement**: OPC-01, OPC-02, OPC-03, OPC-04

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Calendário padrão (teste em 2025-12-31): 3 e 6 meses treinam em 2023-12-31, 2024-06-30 e 2024-12-31; 12 meses, em 2023-12-31 e 2024-06-30. Calendário da primeira avaliação (teste em 2026-05-31): 12 meses treinam em 2024-05-31 e 2024-11-30
- [x] `sobrepoe_teste` verdadeiro só em 12 meses, nos dois calendários. Em 6 meses o alvo termina no corte de teste e fica falso
- [x] O fim do alvo de 12 meses na validação é o fim do alvo de 6 meses no teste, nos dois calendários. É o que faz `exigir_base_atual` cobrir OPC-04
- [x] Alvos em (3, 6, 12) meses: primeira compra no mês 9 dá `(1, 1, 0)`; nenhuma compra, `(1, 1, 1)`; compra no mês 2, `(0, 0, 0)`; compra na data exata do fim do alvo conta como compra
- [x] `comparar_janelas` devolve 18 linhas. Espionar `fit`: só os treinos elegíveis chegam a ele, e nenhum calibrador é criado
- [x] As 21 variáveis e `n` da validação são iguais nas três janelas
- [x] Gate check passes: `uv run pytest -m "not integration" -q` e o comando de identidade
- [x] Test count: anteriores + pelo menos 7 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(sensibilidade): compare candidates across 3, 6 and 12 month targets`

---

### T3: Comando `sensibilidade`

**What**: A consulta da próxima compra, `rodar_sensibilidade` e o comando.
**Where**: `sql/200_proxima_compra.sql`, `src/projeto_a/sensibilidade.py` (modify), `src/projeto_a/__main__.py` (modify), `Makefile` (modify), `tests/unit/test_cli.py` (modify), `tests/integration/test_sensibilidade.py`
**Depends on**: T2
**Reuses**: `congelado.carregar_avaliado`, `conferir_reproducao`, `ler_referencia`, `gravar_tabela`
**Requirement**: OPC-01, OPC-02, OPC-03, OPC-04

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `sensibilidade` no cenário volumoso: código 0 e CSV com 18 linhas, nas colunas do design. O alvo de 6 meses é igual ao de `base_modelo` em todas as linhas
- [x] Taxas na validação: 3m ≥ 6m ≥ 12m, e o mesmo por pessoa
- [x] Apagar as linhas de teste de `base_modelo` e de `populacao` não muda nenhum byte do CSV
- [x] `captura_10` alterada em 0,001 numa linha de `validacao.csv`: código 1, mensagem sem `--nova-avaliacao`, CSV anterior intacto. Alteração de 0,00005: aceita. `n` ou `cortes_de_treino` diferente: recusa
- [x] `fim_cobertura` de 2026-06-29 nos metadados: código 1 com as duas datas, sem nenhum ajuste
- [x] Registro incompleto: código 1 sem ajuste
- [x] `validacao.csv`, `models/`, o registro e as tabelas ficam iguais, por hash e por contagem
- [x] `all` continua com as sete etapas
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` e o comando de identidade
- [x] Test count: anteriores + pelo menos 8 novos pass

**Tests**: integration
**Gate**: build
**Commit**: `feat(cli): add sensibilidade command`

---

### T4: Sensibilidade com dados reais e README

**What**: Uma execução real, o CSV versionado e a subseção "Sensibilidade da janela" em Resultados.
**Where**: `reports/sensibilidade_janela.csv`, `README.md` (modify), `tests/unit/test_readme.py` (modify), `.specs/STATE.md` (Handoff)
**Depends on**: T3
**Reuses**: formato de números de `tests/unit/test_readme.py`
**Requirement**: OPC-03

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] As seis linhas de 6 meses reproduzem `validacao.csv`. O registro do teste tem os mesmos bytes
- [x] O README diz que a comparação é descritiva e que o alvo de 12 meses, (2025-06-30, 2026-06-30], contém todo o período do alvo de teste, (2025-12-31, 2026-06-30]
- [x] O README diz também que 12 meses usa dois cortes de treino, e não três
- [x] O texto não aponta um horizonte ou modelo melhor
- [x] O teste do README confere os números da subseção com o CSV
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`

**Tests**: unit
**Gate**: build
**Commit**: `docs(readme): report target window sensitivity`

---

### T5: Anos no download

**What**: Parâmetro `anos` em `selecionar` e `baixar_bases`, com `ANOS_OPERACOES` como padrão.
**Where**: `src/projeto_a/download.py` (modify), `tests/unit/test_download.py` (modify)
**Depends on**: T1
**Reuses**: `tests/fixtures/portal_falso.py`
**Requirement**: OPC-05

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Sem o parâmetro, a seleção é a de hoje: 2027 fica fora
- [x] Com `anos` de 2023 a 2027, as operações de 2027 entram, e o cadastro continua completo
- [x] Com `anos` até 2026 e o arquivo de 2027 no portal, ele não é baixado
- [x] Gate check passes: `uv run pytest -m "not integration" -q` e o comando de identidade
- [x] Test count: anteriores + pelo menos 3 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(download): let callers choose the operation years`

---

### T6: Variáveis do corte mensal

**What**: `corte_mensal`, `criar_engine_mensal`, a população sem alvo e o procedimento `recalcular_variaveis`.
**Where**: `src/projeto_a/mensal.py`, `sql/300_populacao_mensal.sql`, `tests/conftest.py` (modify), `tests/integration/conftest.py` (modify), `tests/unit/test_mensal.py`, `tests/integration/test_mensal.py`
**Depends on**: T5
**Reuses**: `variaveis.TABELAS`, `sql/100`, `sql/120` a `sql/130`
**Requirement**: OPC-05, OPC-07

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `tests/conftest.py` troca `mensal.SCHEMA` por um nome temporário na sessão inteira. Nenhum teste alcança o schema `mensal` real. A fixture de integração cria e apaga o schema temporário
- [x] `corte_mensal`: 2026-12-23 dá 2026-11-30; 2027-01-15 dá 2026-12-31; 2027-02-10 dá 2027-01-31; 2028-03-10 dá 2028-02-29. O `m` é o recebido: testar 12 e 17
- [x] Paridade: com os mesmos arquivos e corte em `CORTE_TESTE`, a população e as 21 variáveis são iguais às de `base_modelo`. Todo `alvo` é nulo
- [x] Operações e adesões com data posterior ao corte não mudam nenhuma linha
- [x] Três chamadas seguidas dão o mesmo resultado. A chamada com nome qualificado, de uma conexão com outro `search_path`, também
- [x] Com a trava em outra conexão, o procedimento falha. Com a trava na própria, funciona
- [x] `public` e o schema histórico não ganham nem perdem tabelas ou linhas
- [x] Gate check passes: `uv run pytest -q` e o comando de identidade
- [x] Test count: anteriores + pelo menos 9 novos pass

**Tests**: unit + integration
**Gate**: full
**Commit**: `feat(mensal): compute monthly features in an isolated schema`

---

### T7: Carga e cobertura mensais

**What**: `validar_lote_mensal`, `carregar_lote` e `conferir_cobertura`.
**Where**: `src/projeto_a/mensal.py` (modify), `tests/fixtures/sintetico.py` (modify: lote com dezembro de 2026 e janeiro de 2027), `tests/integration/test_mensal.py` (modify)
**Depends on**: T6
**Reuses**: `carga.validar_lote`, `carregar_operacoes`, `carregar_investidores`, `reconciliar_origens`, `limpar_cadastro`, `sql/032_cobertura_temporal.sql`
**Requirement**: OPC-05

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Lote de 2023 a 2027: aceito com os cinco anos. Sem o arquivo de 2027: recusado. `carga.ANOS_OPERACOES` volta ao valor original nos dois casos
- [x] Um ZIP renomeado troca a origem sem deixar linhas da anterior nem duplicar operações
- [x] Última operação a 4 dias do corte: aceita. A 5 dias: `CoberturaInsuficiente` com as duas datas. Corte de 2027-01-31, um domingo, com última operação em 2027-01-29: aceito
- [x] Um mês sem operações dentro do histórico: recusado, citando o mês. Julho de 2026: aviso no log e continua. Corte de 2027-07-31: julho de 2026 já está fora, sem aviso
- [x] Um ano sem nenhuma operação válida da amostra: erro
- [x] O schema histórico fica igual, por contagem e por hash do conteúdo
- [x] Gate check passes: `uv run pytest -q` e o comando de identidade
- [x] Test count: anteriores + pelo menos 8 novos pass

**Tests**: integration
**Gate**: full
**Commit**: `feat(mensal): load monthly sources and check coverage`

---

### T8: Pontuação

**What**: `pontuar`, com probabilidade e decil.
**Where**: `src/projeto_a/mensal.py` (modify), `tests/unit/test_mensal.py` (modify)
**Depends on**: T7
**Reuses**: `avaliacao.ordenar`, `amostra.bucket`, `modelos.ranking`, `variaveis.checar_colunas`
**Requirement**: OPC-05

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Com calibrador, a probabilidade é a dele. Sem calibrador, a do modelo. A base de entrada tem `alvo` todo nulo
- [x] Decil 10 com os maiores riscos. Com 1.000 linhas, 100 por decil; com 1.005, 100 ou 101
- [x] Empate no escore resolvido pelo bucket: a ordem das linhas de entrada não muda o resultado
- [x] Com a recência escolhida, a ordem usa os dias brutos
- [x] `FEATURES` com `genero` (monkeypatch): `LeakageError` antes de pontuar
- [x] Gate check passes: `uv run pytest -m "not integration" -q` e o comando de identidade
- [x] Test count: anteriores + pelo menos 5 novos pass

**Tests**: unit
**Gate**: quick
**Commit**: `feat(mensal): score monthly cut with the frozen model`

---

### T9: Lote aplicado e publicação

**What**: As duas tabelas, `identidade`, `lote_vigente` e `publicar_lote`.
**Where**: `sql/310_risco_atual.sql`, `src/projeto_a/mensal.py` (modify), `tests/unit/test_mensal.py` (modify), `tests/integration/test_mensal.py` (modify)
**Depends on**: T8
**Reuses**: `versoes.versao_etapa`
**Requirement**: OPC-05, OPC-06

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] `identidade` não muda com a ordem do manifesto, nem com `last_modified`. Muda com o sha256 de um arquivo, o corte, a impressão e o código de `mensal.py`, `congelado.py`, `download.py` ou `sql/3xx`
- [x] `lote_vigente` falso sem as tabelas, sem a linha do lote, com uma linha de `risco_atual` a menos e com uma probabilidade alterada na última casa
- [x] Falha entre as duas escritas: `risco_atual` e `ultimo_lote_aplicado` continuam iguais aos de antes
- [x] Uma leitura concorrente durante a publicação vê o lote anterior inteiro
- [x] `ultimo_lote_aplicado` nunca tem mais de uma linha
- [x] Gate check passes: `uv run pytest -q` e o comando de identidade
- [x] Test count: anteriores + pelo menos 8 novos pass

**Tests**: unit + integration
**Gate**: full
**Commit**: `feat(mensal): publish risk and applied batch in one transaction`

---

### T10: Comando `atualizar`

**What**: `atualizar(hoje)` na ordem do design, com a trava, e o comando.
**Where**: `src/projeto_a/mensal.py` (modify), `src/projeto_a/__main__.py` (modify), `Makefile` (modify), `tests/unit/test_cli.py` (modify), `tests/integration/test_atualizar.py`
**Depends on**: T9
**Reuses**: `tests/fixtures/portal_falso.py`, fixture `avaliado`
**Requirement**: OPC-05, OPC-06, OPC-07

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Primeira execução, sem lote aplicado: aplica A. A segunda termina com código 0 e não muda `risco_atual`, o lote nem o `xmin` das linhas
- [x] Baixar B e falhar na pontuação: A continua vigente. Repetir com B em cache, sem mudar bytes: B é publicado uma vez. A execução seguinte não grava nada
- [x] O mesmo com a falha entre as duas escritas da publicação
- [x] Apagar `risco_atual` com os arquivos em cache: recalcula
- [x] `hoje` em 2027-02-10, com o ZIP de 2027: aplica o corte de 2027-01-31. `config.ANOS_OPERACOES` continua de 2023 a 2026
- [x] Portal fora do ar e cobertura insuficiente: código 1, lote anterior vigente
- [x] Modelo incompatível: código 1 antes de consultar o portal
- [x] Trava ocupada: código 1 antes de consultar o portal. Depois de uma falha, a trava está livre
- [x] O schema histórico, `data/raw`, `models/`, `reports/` e o registro ficam iguais, por hash, em todos os casos
- [x] O log cita os arquivos novos e o número de linhas gravadas, sem nenhum código de investidor
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` e o comando de identidade
- [x] Test count: anteriores + pelo menos 10 novos pass

**Tests**: integration
**Gate**: build
**Commit**: `feat(cli): add atualizar command for the monthly risk table`

---

### T11: Agenda do pg_cron

**What**: `sql/900_agenda.sql` e a seção do README sobre a rotina mensal.
**Where**: `sql/900_agenda.sql`, `README.md` (modify), `tests/unit/test_mensal.py` (modify), `tests/unit/test_readme.py` (modify), `tests/integration/test_atualizar.py` (modify)
**Depends on**: T10
**Reuses**: procedimento da T6
**Requirement**: OPC-07

**Tools**:
- MCP: Context7 (`/citusdata/pg_cron`)
- Skill: NONE

**Done when**:
- [x] O arquivo tem um só comando, com `CALL mensal.recalcular_variaveis()`, e não cita `risco_atual` nem `ultimo_lote_aplicado`
- [x] Depois de `atualizar`, a chamada do procedimento não muda `risco_atual` nem o lote, e a execução seguinte de `atualizar` não grava nada
- [x] Conferido à mão num contêiner descartável, separado do `projeto-a-db`, com o pg_cron instalado: o job aparece em `cron.job`, roda com um horário próximo e termina com sucesso em `cron.job_run_details`. Aplicar o arquivo duas vezes deixa um só job. Resultado anotado no Handoff e contêiner apagado
- [x] O README explica: o que `atualizar` faz, o agendamento no sistema (Agendador de Tarefas e cron), as três configurações do pg_cron, o fuso horário do agendamento, a ordem entre os dois e que só `atualizar` confirma o lote. Avisa também da lacuna de julho de 2026
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` e o comando de identidade
- [x] Test count: anteriores + pelo menos 3 novos pass

**Tests**: unit + integration
**Gate**: build
**Commit**: `feat(sql): schedule monthly feature recalculation with pg_cron`

---

### T12: Carga mensal com dados reais

**What**: Duas execuções reais de `atualizar` e a conferência do histórico.
**Where**: `.specs/STATE.md` (Handoff)
**Depends on**: T11
**Reuses**: `data/raw/` copiado para `data/mensal/` evita baixar de novo o que não mudou
**Requirement**: OPC-05, OPC-06, OPC-07

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] Pelo menos 10 GB livres em `C:` e 3 GB em `D:` antes de começar
- [x] A primeira execução aplica o corte do mês anterior. A segunda não grava nada. Tempos anotados
- [x] Antes e depois: mesma contagem nas tabelas históricas, mesmos hashes em `models/`, `reports/` e no registro
- [x] Anotados só agregados: número de investidores, probabilidade média e corte. Nenhum código de investidor no Handoff
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`

**Tests**: none
**Gate**: build
**Commit**: `docs(specs): record the first real monthly update`

---

### T13: API de risco

**What**: O projeto `api/` com `GET /risco/{codigo}`, seus testes e o passo no CI.
**Where**: `api/pyproject.toml`, `api/uv.lock`, `api/risco_api.py`, `api/test_risco_api.py`, `.github/workflows/ci.yml` (modify)
**Depends on**: T9 e a decisão do usuário a favor da API
**Reuses**: `sql/310_risco_atual.sql`
**Requirement**: OPC-08, OPC-09, OPC-10, OPC-11

**Tools**:
- MCP: Context7 (`/websites/fastapi_tiangolo`)
- Skill: NONE

**Done when**:
- [x] Código presente: 200 com exatamente `codigo`, `corte`, `probabilidade`, `decil` e `versao_modelo`
- [x] Código ausente: 404 com a mesma mensagem para qualquer código
- [x] `abc`, `1234567890123`, `12a`, `-1` e algarismos árabes: 422 sem nenhuma consulta ao banco. Doze dígitos: aceito
- [x] Banco fora e `risco_atual` inexistente: 503. A resposta não contém usuário, senha, host nem porta da URL
- [x] Os testes usam um schema temporário e nunca o `mensal` real
- [x] O `uv.lock` da raiz tem o mesmo hash de antes
- [ ] O CI roda `uv sync --locked --project api` e `uv run --project api pytest api -q`, e fica verde. **Feito em parte (2026-12-24)**: os dois passos estão em `ci.yml`, e os mesmos comandos passam nesta máquina. O "fica verde" só pode ser conferido depois do envio da branch, que o usuário ainda não autorizou
- [x] Gate check passes: `uv run --project api --env-file .env pytest api -q`, o gate build e o comando de identidade
- [x] Test count: pelo menos 9 pass em `api/`

**Tests**: integration
**Gate**: API + build
**Commit**: `feat(api): serve risk by investor code from the monthly table`

---

### T14: README da API

**What**: Seção curta com o comando, um exemplo sintético e o aviso de uso local.
**Where**: `README.md` (modify), `tests/unit/test_readme.py` (modify), `.specs/STATE.md` (Handoff)
**Depends on**: T13
**Reuses**: —
**Requirement**: OPC-08

**Tools**:
- MCP: NONE
- Skill: NONE

**Done when**:
- [x] O comando do README sobe a API em `127.0.0.1` e responde 200 a um código real, conferido à mão. O código não é anotado
- [x] O exemplo usa valores inventados e diz isso
- [x] Aviso: sem autenticação, só para demonstração local
- [x] Se a T12 não foi feita, o README diz que a API responde 503 até o primeiro `atualizar`
- [x] Gate check passes: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`

**Tests**: unit
**Gate**: build
**Commit**: `docs(readme): document the local risk API`

---

## Parallel Execution Map

```
Phase 1 (Sequential):
  T1

Phase 2 (Sequential):
  T1 complete, then:
    T2 ──→ T3 ──→ T4

Phase 3 (Sequential):
  T1 complete, then:
    T5 ──→ T6 ──→ T7 ──→ T8 ──→ T9 ──→ T10 ──→ T11 ──→ T12

Phase 4 (Sequential, decisão do usuário em 2026-12-24):
  T9 complete, then:
    T13 ──→ T14
```

Nenhuma task tem `[P]`. Os testes de integração dividem um PostgreSQL, e `__main__.py`, `Makefile`, `README.md` e `mensal.py` aparecem em várias tasks. As fases 2 e 3 não dependem uma da outra, mas devem rodar uma de cada vez.

São quatro fases. No Execute, a skill oferece um agente por fase, e o usuário decide.

---

## Task Granularity Check

| Task | Scope | Status |
| ---- | ----- | ------ |
| T1: modelos congelados | 1 função + 1 renomeação | ✅ Granular |
| T2: janelas e comparação | 3 funções puras do mesmo fluxo | ⚠️ OK (coesas) |
| T3: comando sensibilidade | 1 consulta + casca + CLI | ⚠️ OK (uma execução) |
| T4: dados reais e README | Execução + 1 subseção | ✅ Granular |
| T5: anos no download | 1 parâmetro | ✅ Granular |
| T6: variáveis mensais | Corte + procedimento | ⚠️ OK (o procedimento só roda com o corte) |
| T7: carga e cobertura | 3 funções da mesma etapa | ⚠️ OK (coesas) |
| T8: pontuação | 1 função | ✅ Granular |
| T9: lote aplicado | 2 tabelas + 3 funções | ⚠️ OK (uma transação) |
| T10: comando atualizar | 1 função + CLI | ✅ Granular |
| T11: agenda | 1 SQL + 1 seção | ✅ Granular |
| T12: dados reais | Execução | ✅ Granular |
| T13: API | 1 endpoint + projeto + CI | ⚠️ OK (o endpoint não roda sem o projeto) |
| T14: README da API | 1 seção | ✅ Granular |

## Diagram-Definition Cross-Check

| Task | Depends On (task body) | Diagram Shows | Status |
| ---- | ---------------------- | ------------- | ------ |
| T1 | None | início | ✅ Match |
| T2 | T1 | T1 → T2 | ✅ Match |
| T3 | T2 | T2 → T3 | ✅ Match |
| T4 | T3 | T3 → T4 | ✅ Match |
| T5 | T1 | T1 → T5 | ✅ Match |
| T6 | T5 | T5 → T6 | ✅ Match |
| T7 | T6 | T6 → T7 | ✅ Match |
| T8 | T7 | T7 → T8 | ✅ Match |
| T9 | T8 | T8 → T9 | ✅ Match |
| T10 | T9 | T9 → T10 | ✅ Match |
| T11 | T10 | T10 → T11 | ✅ Match |
| T12 | T11 | T11 → T12 | ✅ Match |
| T13 | T9 | T9 → T13 | ✅ Match |
| T14 | T13 | T13 → T14 | ✅ Match |

## Test Co-location Validation

| Task | Code Layer Created/Modified | Matrix Requires | Task Says | Status |
| ---- | --------------------------- | --------------- | --------- | ------ |
| T1 | Casca com banco | integration | integration | ✅ OK |
| T2 | Funções puras | unit | unit | ✅ OK |
| T3 | SQL + casca + CLI | integration | integration | ✅ OK |
| T4 | README | unit | unit | ✅ OK |
| T5 | Download | unit | unit | ✅ OK |
| T6 | Função pura + SQL | unit + integration | unit + integration | ✅ OK |
| T7 | SQL + casca com banco | integration | integration | ✅ OK |
| T8 | Função pura | unit | unit | ✅ OK |
| T9 | Função pura + SQL + casca | unit + integration | unit + integration | ✅ OK |
| T10 | Casca com banco + CLI | integration | integration | ✅ OK |
| T11 | `sql/900` + README | unit + integration | unit + integration | ✅ OK (agendamento real: lacuna declarada) |
| T12 | Execução real | none | none | ✅ OK |
| T13 | API | integration | integration | ✅ OK |
| T14 | README | unit | unit | ✅ OK |

## Requirement Coverage

| Requirement | Tasks |
| ----------- | ----- |
| OPC-01 | T1, T2, T3 |
| OPC-02 | T2, T3 |
| OPC-03 | T2, T3, T4 |
| OPC-04 | T2, T3 |
| OPC-05 | T1, T5, T6, T7, T8, T9, T10, T12 |
| OPC-06 | T9, T10, T12 |
| OPC-07 | T6, T10, T11, T12 |
| OPC-08 | T13, T14 |
| OPC-09 | T13 |
| OPC-10 | T13 |
| OPC-11 | T13 |

## Tools per task (to confirm before Execute)

MCPs disponíveis: Context7. Skills: `tlc-spec-driven`, `ponytail`. Uso por task no campo **Tools**; confirmar antes do Execute. Esforço por AD-011: `high` nas fases 1 a 3 e `medium` na fase 4.
