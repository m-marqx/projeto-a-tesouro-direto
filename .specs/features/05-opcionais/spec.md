# 05 — Opcionais: sensibilidade da janela, carga mensal e API — Specification

**Status**: Draft (só especificação; design e tasks quando houver tempo, depois da feature 04)
**PRD**: Projeto A (RF13, RF15, RF16, todos Opcionais; questão em aberto "o projeto entrega uma API ou só o relatório?")
**Scope**: Large se tudo for feito; cada história é independente e pode ser feita sozinha

## Problem Statement

As três extensões só entram após a publicação. A sensibilidade descreve como os resultados variam com o horizonte, mantendo congeladas as decisões da feature 03. A carga mensal e a API mostram o uso operacional. Nenhuma extensão altera a base histórica, os artefatos dos modelos ou o registro do teste.

## Goals

- [ ] `reports/sensibilidade_janela.csv` com as métricas de validação para alvos de 3, 6 e 12 meses.
- [ ] Rotina mensal que carrega as novas operações e recalcula o risco, se houver ambiente com pg_cron.
- [ ] `GET /risco/{codigo}` devolvendo o risco de um investidor da amostra, se a questão em aberto for decidida a favor da API.

## Out of Scope

| Feature | Reason |
| ------- | ------ |
| Escolher o horizonte ou o modelo com a sensibilidade, pontuar o corte de teste ou apresentar a janela de 12 meses como validação independente do teste | Há sobreposição de períodos. A análise é retrospectiva e posterior à publicação |
| Retreinar o modelo em produção | Não objetivo do PRD |
| Autenticação, implantação em nuvem e monitoramento da API | Demonstração local; não objetivo do PRD |

---

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --------------------- | -------------- | --------- | ---------- |
| Onde medir a sensibilidade | No corte de validação, após a publicação, com os seis candidatos e hiperparâmetros da feature 03 fixos | O alvo de 12 meses inclui o período do alvo de teste. A análise não reabre seleção, calibração ou avaliação | n |
| Cortes de treino por janela | Os de `CORTES` cujo alvo termina até o corte de validação: no padrão, 3 e 6 meses usam os 3 cortes; 12 meses usam 2024-05-31 e 2024-11-30. Datas acompanham o calendário recuado | Alvo de treino que passa do corte de validação vaza o período avaliado | n |
| Variáveis na sensibilidade | As mesmas 21 da feature 02, copiadas da base de 6 meses, incluindo `valor_a_vencer_6m` com horizonte de 6 meses e o mesmo m histórico. População e corte de validação são idênticos entre janelas | Só os alvos e os cortes de treino elegíveis mudam; permite comparar a taxa base na mesma população | y |
| pg_cron | Exige PostgreSQL em Linux (WSL ou Docker); nesta máquina não roda (AD-002). Premissa: a carga mensal fica como comando Python agendado pelo sistema, e o pg_cron só recalcula as variáveis no ambiente Linux | O download e a pontuação são Python; o pg_cron só executa SQL | n |
| Corte da carga mensal | Último dia do mês anterior. Selecionar operações de 2023 até o ano desse corte, inclusive, sem alterar `ANOS_OPERACOES` do experimento. Usar o modelo congelado da feature 03 | A rotina mensal acompanha a virada do ano em área separada | n |
| API ou só relatório | **Só relatório** até o usuário decidir; a API fica especificada aqui | Questão em aberto do PRD | n |
| Conteúdo da API | Código, corte, probabilidade calibrada, decil de risco e versão do modelo; nenhum campo do cadastro | Privacidade (RNF06) e AD-008 | n |
| Fonte da API | Tabela `risco_atual` pré-calculada; a API só lê | Resposta rápida e sem lógica de modelo no serviço | n |

**Open questions:** "API ou só relatório?" segue aberta no PRD; o padrão acima vale até a decisão.

---

## User Stories

### P3: Sensibilidade da janela do alvo

**User Story**: Como avaliador, quero saber se o resultado muda quando o abandono é medido em 3 ou 12 meses, para julgar a escolha dos 6 meses.

**Why P3**: RF13 é Opcional no PRD.

**Acceptance Criteria**:

1. WHEN a sensibilidade roda THEN system SHALL exigir registro concluído para o contexto histórico e decisões congeladas. Para cada k em {3, 6, 12}, montar os limites por `cortes.montar_cortes(CORTE_TESTE, meses_alvo=k, inicio_cobertura=inicio_cobertura_da_base)` e calcular em área temporária somente alvos dos treinos elegíveis e da validação. Preservar a população e as 21 variáveis, inclusive `valor_a_vencer_6m` e m, sem consultar linhas de teste da `base_modelo`.
2. WHEN os modelos são ajustados para k THEN system SHALL reproduzir em memória as seis configurações de `CANDIDATOS` com as mesmas sementes e pré-processamento. Usar só treinos cujo fim do alvo é ≤ corte de validação e pontuar somente a validação, antes de qualquer recalibração. Não selecionar outro horizonte, modelo ou calibrador nem persistir os ajustes auxiliares.
3. WHEN termina THEN `reports/sensibilidade_janela.csv` SHALL conter 18 linhas, uma por janela e candidato, com `janela_meses`, `modelo`, `cortes_de_treino`, `n`, `taxa_base`, `pr_auc`, `roc_auc`, `brier`, `captura_10`, `fim_alvo` e `sobrepoe_teste`. Conferir as seis linhas de 6 meses contra `validacao.csv` por id, cortes e n exatos, mesmas ausências e cinco métricas com `atol=1e-4` e `rtol=0`. Divergência impede publicação. Não comparar flags de decisão nem impressão.
4. WHEN o fim do alvo de 12 meses na validação excede `fim_cobertura` da carga efetiva THEN system SHALL parar com código 1 antes de ajustar ou publicar, citando as duas datas.
5. WHEN o intervalo observado da validação intersecta o intervalo do alvo de teste THEN marcar `sobrepoe_teste = true` e informar no README a interseção e a natureza descritiva da comparação. No padrão, a janela (2025-11-30, 2026-11-30] contém todo o período (2026-05-31, 2026-11-30]. Com recuo, a interseção é (2026-04-30, 2026-10-31].

**Independent Test** — Verificar `alvo_3m ≥ alvo_6m ≥ alvo_12m` por pessoa e a mesma ordem das taxas na população comum. Primeira compra no mês 9 dá `(1, 1, 0)`, nenhuma compra dá `(1, 1, 1)` e compra no mês 2 dá `(0, 0, 0)`. Nos dois calendários, só 12 meses tem sobreposição. Conferir as seis referências de 6 meses, provocar divergência em captura e garantir que validação, modelos, base e registro históricos permanecem intactos.

---

### P3: Carga mensal e recálculo do risco

**User Story**: Como analista de CRM, quero a lista de risco atualizada todo mês sem rodar nada à mão.

**Why P3**: RF15 é Opcional no PRD.

**Acceptance Criteria**:

1. WHEN `python -m projeto_a atualizar` roda THEN system SHALL resolver o corte mensal e obter os ZIPs no cache mensal, validando versão, conteúdo e manifesto conforme ING-02/04. Selecionar os anos de operações de 2023 até o ano do corte, inclusive, e todo o cadastro. Comparar o conjunto verificado de (dataset, recurso, sha256), corte, amostra, configuração de cálculo e impressão do modelo com `ultimo_lote_aplicado` no banco. O manifesto local serve apenas ao download.
2. WHEN a identidade coincidir com `ultimo_lote_aplicado` e a saída correspondente estiver íntegra THEN system SHALL terminar com código 0 sem reescrever `risco_atual` ou o lote. Se faltar a referência ou a saída, recalcular mesmo com arquivos em cache.
3. WHEN a atualização for necessária THEN SHALL reconciliar as origens em tabelas mensais isoladas e verificar a cobertura do histórico e do corte. Calcular as variáveis com as mesmas regras e o m do modelo de origem, sem alvo futuro. Pontuar com o modelo congelado e gravar `risco_atual` (código, corte, probabilidade, decil, impressão da avaliação de origem) e `ultimo_lote_aplicado` na mesma transação. Qualquer falha preserva ambos. Uma repetição retoma o lote ainda não aplicado.
4. WHERE o PostgreSQL roda em Linux com pg_cron THEN `sql/900_agenda.sql` SHALL agendar com `cron.schedule` apenas o recálculo auxiliar em SQL no schema mensal. O README deve indicar como coordená-lo com o download e a pontuação no agendador do sistema. Só `atualizar` confirma o lote.
5. WHEN o recálculo roda THEN os arquivos históricos, as tabelas da avaliação, o corte de teste, os modelos e `reports/teste_registro.json` SHALL ficar intactos. Saídas mensais e metadados ficam separados dos de AD-010.

**Independent Test** — Aplicar A. Baixar B e falhar na pontuação e, em outro cenário, entre as duas escritas da transação. Nos dois casos A continua vigente. Repetir com B em cache, sem mudar bytes, e verificar que B é publicado uma vez. A execução seguinte não grava nada. Testar também a primeira execução sem lote aplicado, um ZIP renomeado, cobertura insuficiente e o corte de 2027-01-31 com o ZIP de 2027, preservando os anos do experimento.

---

### P3: API de pontuação

**User Story**: Como sistema de CRM, quero consultar o risco de um investidor da amostra por HTTP.

**Why P3**: RF16 é Opcional no PRD e depende da questão em aberto.

**Acceptance Criteria**:

1. WHEN `GET /risco/{codigo}` recebe um código presente em `risco_atual` THEN system SHALL responder 200 com `codigo`, `corte`, `probabilidade`, `decil` e `versao_modelo`, e SHALL NOT incluir nenhum campo do cadastro.
2. WHEN o código não está em `risco_atual` (fora da amostra ou sem compra em 12 meses) THEN system SHALL responder 404 com uma mensagem que não diz se o código existe na base completa.
3. WHEN o código tem formato inválido (não numérico ou com mais de 12 dígitos) THEN system SHALL responder 422 sem consultar o banco.
4. WHEN o banco está fora THEN system SHALL responder 503 sem expor a URL de conexão.

**Independent Test**: `TestClient` do FastAPI com `risco_atual` sintético: 200, 404, 422 e 503.

---

## Implicit-Requirement Dimensions Sweep

| Dimension | Coverage |
| --------- | -------- |
| Input validation & bounds | Código validado na API (OPC-09); datas da janela conferidas contra a carga (OPC-04) |
| Failure / partial-failure states | `risco_atual` e `ultimo_lote_aplicado` mudam juntos. Falha após download não avança a referência aplicada (OPC-05) |
| Idempotency / retry / duplicate handling | O lote aplicado define o que pode ser pulado. Downloads em cache podem estar pendentes de pontuação (OPC-06) |
| Auth boundaries & rate limits | API só local, sem autenticação (fora do escopo, declarado); não expõe campos do cadastro (OPC-08) |
| Concurrency / ordering | Uma execução de `atualizar` por vez; a API só lê |
| Data lifecycle / expiry | `risco_atual` substituído a cada mês; nada em nível de investidor no git (AD-008) |
| Observability | Log de `atualizar` com arquivos novos e linhas gravadas |
| External-dependency failure | Portal fora: `atualizar` termina com código 1 sem tocar em `risco_atual`; banco fora: API 503 (OPC-11) |
| State-transition integrity | Nenhuma extensão altera teste ou decisões congeladas. Registrar a sobreposição da análise de 12 meses (OPC-03, OPC-07) |

---

## Requirement Traceability

| Requirement ID | Story | PRD | Phase | Status |
| -------------- | ----- | --- | ----- | ------ |
| OPC-01 | P3: Sensibilidade (AC1) | RF13 | Specify | Pending |
| OPC-02 | P3: Sensibilidade (AC2) | RF13 | Specify | Pending |
| OPC-03 | P3: Sensibilidade (AC3, AC5) | RF13 | Specify | Pending |
| OPC-04 | P3: Sensibilidade (AC4) | RF13 | Specify | Pending |
| OPC-05 | P3: Carga mensal (AC1, AC3) | RF15 | Specify | Pending |
| OPC-06 | P3: Carga mensal (AC2) | RF15 | Specify | Pending |
| OPC-07 | P3: Carga mensal (AC4, AC5) | RF15 | Specify | Pending |
| OPC-08 | P3: API (AC1) | RF16, RNF06 | Specify | Pending |
| OPC-09 | P3: API (AC3) | RF16 | Specify | Pending |
| OPC-10 | P3: API (AC2) | RF16 | Specify | Pending |
| OPC-11 | P3: API (AC4) | RF16 | Specify | Pending |

**Coverage:** 11 total, 0 mapped to tasks (design e tasks pendentes), 11 unmapped.

---

## Success Criteria

- [ ] Sensibilidade publicada como análise descritiva, com sobreposição de 12 meses informada e seis referências de 6 meses reproduzidas.
- [ ] Carga mensal retoma falhas, cobre a virada do ano e não regrava um lote já aplicado com sucesso.
- [ ] API responde 200, 404, 422 e 503 nos casos definidos, sem campo do cadastro.
