# 05 — Opcionais: sensibilidade da janela, carga mensal e API — Specification

**Status**: Draft (só especificação; design e tasks quando houver tempo, depois da feature 04)
**PRD**: Projeto A (RF13, RF15, RF16, todos Opcionais; questão em aberto "o projeto entrega uma API ou só o relatório?")
**Scope**: Large se tudo for feito; cada história é independente e pode ser feita sozinha

## Problem Statement

Três extensões do PRD só valem depois da publicação. A sensibilidade da janela responde a um risco do próprio PRD: os 6 meses são arbitrários. A carga mensal e a API mostram como o modelo viraria rotina. Nenhuma delas pode mexer no corte de teste já avaliado.

## Goals

- [ ] `reports/sensibilidade_janela.csv` com as métricas de validação para alvos de 3, 6 e 12 meses.
- [ ] Rotina mensal que carrega as novas operações e recalcula o risco, se houver ambiente com pg_cron.
- [ ] `GET /risco/{codigo}` devolvendo o risco de um investidor da amostra, se a questão em aberto for decidida a favor da API.

## Out of Scope

| Feature | Reason |
| ------- | ------ |
| Avaliar as janelas de 3 e 12 meses no corte de teste | O teste já foi usado uma vez (feature 03) |
| Retreinar o modelo em produção | Não objetivo do PRD |
| Autenticação, implantação em nuvem e monitoramento da API | Demonstração local; não objetivo do PRD |

---

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --------------------- | -------------- | --------- | ---------- |
| Onde medir a sensibilidade | Só no corte de validação, com a mesma escolha de modelos da feature 03 | O teste não pode ser reutilizado | n |
| Cortes de treino por janela | Os da grade cujo alvo termina até o corte de validação: 3 e 6 meses usam os 3 cortes; 12 meses usam 2024-05-31 e 2024-11-30 | Alvo de treino que passa do corte de validação vaza o período avaliado | n |
| Variáveis na sensibilidade | As mesmas 21 da feature 02; `valor_a_vencer_6m` mantém o horizonte de 6 meses | Isola o efeito da janela do alvo | n |
| pg_cron | Exige PostgreSQL em Linux (WSL ou Docker); nesta máquina não roda (AD-002). Premissa: a carga mensal fica como comando Python agendado pelo sistema, e o pg_cron só recalcula as variáveis no ambiente Linux | O download e a pontuação são Python; o pg_cron só executa SQL | n |
| Corte da carga mensal | Último dia do mês anterior; o modelo continua o da feature 03 (sem retreino) | "Recálculo do risco", não novo modelo | n |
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

1. WHEN a sensibilidade roda THEN system SHALL montar o alvo de cada janela k ∈ {3, 6, 12} com `cortes.montar_cortes(meses_alvo=k)`, com as datas da tabela de cortes e sem tocar no alvo de 6 meses da `base_modelo`.
2. WHEN os modelos são treinados para a janela k THEN system SHALL usar só os cortes de treino cujo fim do alvo é ≤ 2025-11-30 e SHALL pontuar só o corte de validação.
3. WHEN termina THEN `reports/sensibilidade_janela.csv` SHALL ter, por janela e modelo: cortes de treino, n, taxa base, PR-AUC, ROC-AUC, Brier e captura com 10%. A linha de 6 meses SHALL bater com `reports/validacao.csv`.
4. WHEN o fim do alvo de 12 meses no corte de validação passa da data máxima da carga THEN system SHALL sair com código 1 citando as duas datas.

**Independent Test**: Base sintética em que o abandono só aparece depois de 9 meses: a taxa base cresce de 3 para 12 meses e a linha de 6 meses repete a validação da feature 03.

---

### P3: Carga mensal e recálculo do risco

**User Story**: Como analista de CRM, quero a lista de risco atualizada todo mês sem rodar nada à mão.

**Why P3**: RF15 é Opcional no PRD.

**Acceptance Criteria**:

1. WHEN `python -m projeto_a atualizar` roda THEN system SHALL baixar só os ZIPs com sha256 diferente do manifest, carregar as operações novas, calcular as variáveis no último fim de mês e gravar `risco_atual` (código, corte, probabilidade, decil, impressão do modelo).
2. WHEN não há arquivo novo THEN system SHALL terminar com código 0 sem mudar `risco_atual`.
3. WHERE o PostgreSQL roda em Linux com pg_cron THEN `sql/900_agenda.sql` SHALL agendar com `cron.schedule` o recálculo das variáveis em SQL, e o README SHALL dizer que o download e a pontuação ficam no agendador do sistema.
4. WHEN o recálculo roda THEN o corte de teste e `reports/teste_registro.json` SHALL ficar intactos.

**Independent Test**: Duas execuções seguidas com o mesmo manifest: a segunda não muda nada; com um ZIP sintético novo, `risco_atual` ganha o corte novo.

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
| Failure / partial-failure states | `atualizar` grava `risco_atual` numa transação; falha mantém a versão anterior (OPC-05) |
| Idempotency / retry / duplicate handling | Sem arquivo novo, nada muda (OPC-06) |
| Auth boundaries & rate limits | API só local, sem autenticação (fora do escopo, declarado); não expõe campos do cadastro (OPC-08) |
| Concurrency / ordering | Uma execução de `atualizar` por vez; a API só lê |
| Data lifecycle / expiry | `risco_atual` substituído a cada mês; nada em nível de investidor no git (AD-008) |
| Observability | Log de `atualizar` com arquivos novos e linhas gravadas |
| External-dependency failure | Portal fora: `atualizar` termina com código 1 sem tocar em `risco_atual`; banco fora: API 503 (OPC-11) |
| State-transition integrity | O registro do teste nunca muda nesta feature (OPC-07) |

---

## Requirement Traceability

| Requirement ID | Story | PRD | Phase | Status |
| -------------- | ----- | --- | ----- | ------ |
| OPC-01 | P3: Sensibilidade (AC1) | RF13 | Specify | Pending |
| OPC-02 | P3: Sensibilidade (AC2) | RF13 | Specify | Pending |
| OPC-03 | P3: Sensibilidade (AC3) | RF13 | Specify | Pending |
| OPC-04 | P3: Sensibilidade (AC4) | RF13 | Specify | Pending |
| OPC-05 | P3: Carga mensal (AC1) | RF15 | Specify | Pending |
| OPC-06 | P3: Carga mensal (AC2) | RF15 | Specify | Pending |
| OPC-07 | P3: Carga mensal (AC3, AC4) | RF15 | Specify | Pending |
| OPC-08 | P3: API (AC1) | RF16, RNF06 | Specify | Pending |
| OPC-09 | P3: API (AC3) | RF16 | Specify | Pending |
| OPC-10 | P3: API (AC2) | RF16 | Specify | Pending |
| OPC-11 | P3: API (AC4) | RF16 | Specify | Pending |

**Coverage:** 11 total, 0 mapped to tasks (design e tasks pendentes), 11 unmapped.

---

## Success Criteria

- [ ] Sensibilidade publicada no README, com a linha de 6 meses igual à validação.
- [ ] Carga mensal roda duas vezes seguidas sem mudar nada quando não há arquivo novo.
- [ ] API responde 200, 404, 422 e 503 nos casos definidos, sem campo do cadastro.
